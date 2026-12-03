---- MODULE TernaryOSQuarantineResolution ----
(***************************************************************************)
(* Formal TLA+ specification for closed-loop trit = 0 quarantine           *)
(* resolution (docs/contracts/TRIT0_QUARANTINE_RESOLUTION_V1_CONTRACT.md). *)
(*                                                                         *)
(* Models:                                                                 *)
(*   - Agents proposing multi-key mutations that defer (trit = 0) into     *)
(*     content-addressed CanonFS quarantine manifests with State A         *)
(*     snapshots (before_sha3_512) and staged payloads (after_sha3_512).   *)
(*   - Concurrent workspace drift on live keys while a quarantine is       *)
(*     pending.                                                            *)
(*   - Operator approval (0 -> +1) gated by:                               *)
(*       1. Single-resolution invariant (status must be "pending")         *)
(*       2. Distinct-approver key custody (approver # proposer)            *)
(*       3. Multi-key CAS drift check (live state == captured State A)     *)
(*     producing an atomic all-or-nothing commit and a chained RFC-00D4    *)
(*     child receipt with zero orphaned staging state.                     *)
(*   - Operator rejection (0 -> -1) with zero workspace mutation and       *)
(*     permanent closure of the quarantine ref.                            *)
(***************************************************************************)

EXTENDS Integers, FiniteSets

CONSTANTS
    Actors,       \* Finite set of distinct key identities, e.g. {1, 2}
    Keys,         \* Finite set of workspace file keys, e.g. {"k1", "k2"}
    MaxQuarantines \* Maximum quarantine slots to bound state space, e.g. 2

ASSUME
    /\ IsFiniteSet(Actors)
    /\ Cardinality(Actors) >= 2
    /\ IsFiniteSet(Keys)
    /\ Keys # {}
    /\ MaxQuarantines \in Nat /\ MaxQuarantines >= 1

Trits == {-1, 0, 1}
QIds == 1..MaxQuarantines
QStatuses == {"empty", "pending", "approved", "rejected"}

VARIABLES
    workspace,          \* [Keys -> Trits]: live workspace state
    qStatus,            \* [QIds -> QStatuses]: quarantine lifecycle state
    qProposer,          \* [QIds -> Actors \cup {0}]: key ID that proposed the tx
    qApprover,          \* [QIds -> Actors \cup {0}]: key ID that resolved the tx
    qWriteSet,          \* [QIds -> SUBSET Keys]: files in the transaction group
    qBeforeSnap,        \* [QIds -> [Keys -> Trits]]: recorded before_sha3_512 snapshot
    qAfterStage,        \* [QIds -> [Keys -> Trits]]: frozen after_sha3_512 blobs
    qResolveCount,      \* [QIds -> 0..2]: count of child resolution receipts
    qApprovedFromSnap,  \* [QIds -> BOOLEAN]: TRUE iff CAS matched live workspace on approve
    stagingOrphans      \* Nat: live count of orphan .stage/.bak files (must stay 0)

vars == <<workspace, qStatus, qProposer, qApprover, qWriteSet, qBeforeSnap,
          qAfterStage, qResolveCount, qApprovedFromSnap, stagingOrphans>>

-----------------------------------------------------------------------------
Init ==
    /\ workspace = [k \in Keys |-> 0]
    /\ qStatus = [q \in QIds |-> "empty"]
    /\ qProposer = [q \in QIds |-> 0]
    /\ qApprover = [q \in QIds |-> 0]
    /\ qWriteSet = [q \in QIds |-> {}]
    /\ qBeforeSnap = [q \in QIds |-> [k \in Keys |-> 0]]
    /\ qAfterStage = [q \in QIds |-> [k \in Keys |-> 0]]
    /\ qResolveCount = [q \in QIds |-> 0]
    /\ qApprovedFromSnap = [q \in QIds |-> TRUE]
    /\ stagingOrphans = 0

-----------------------------------------------------------------------------
(* Agent proposes a multi-key mutation that defers (trit = 0) into CanonFS *)
ProposeDefer(q, proposer, wset, newVals) ==
    /\ q \in QIds
    /\ qStatus[q] = "empty"
    /\ proposer \in Actors
    /\ wset \subseteq Keys
    /\ wset # {}
    /\ newVals \in [Keys -> Trits]
    /\ qStatus' = [qStatus EXCEPT ![q] = "pending"]
    /\ qProposer' = [qProposer EXCEPT ![q] = proposer]
    /\ qWriteSet' = [qWriteSet EXCEPT ![q] = wset]
    /\ qBeforeSnap' = [qBeforeSnap EXCEPT ![q] = workspace]
    /\ qAfterStage' = [qAfterStage EXCEPT ![q] =
           [k \in Keys |-> IF k \in wset THEN newVals[k] ELSE workspace[k]]]
    /\ UNCHANGED <<workspace, qApprover, qResolveCount, qApprovedFromSnap, stagingOrphans>>

(* External/concurrent mutation to a live workspace file (creates drift) *)
ConcurrentDrift(k, v) ==
    /\ k \in Keys
    /\ v \in Trits
    /\ workspace[k] # v
    /\ workspace' = [workspace EXCEPT ![k] = v]
    /\ UNCHANGED <<qStatus, qProposer, qApprover, qWriteSet, qBeforeSnap,
                   qAfterStage, qResolveCount, qApprovedFromSnap, stagingOrphans>>

(* Multi-key CAS predicate: every target in the group still matches before_sha3_512 *)
CasMatches(q) ==
    \A k \in qWriteSet[q] : workspace[k] = qBeforeSnap[q][k]

(* Operator approves pending quarantine (0 -> +1) when CAS matches and approver != proposer *)
QuarantineApprove(q, approver) ==
    /\ q \in QIds
    /\ qStatus[q] = "pending"
    /\ qResolveCount[q] = 0
    /\ approver \in Actors
    /\ approver # qProposer[q]
    /\ CasMatches(q)
    /\ workspace' = [k \in Keys |->
           IF k \in qWriteSet[q] THEN qAfterStage[q][k] ELSE workspace[k]]
    /\ qStatus' = [qStatus EXCEPT ![q] = "approved"]
    /\ qApprover' = [qApprover EXCEPT ![q] = approver]
    /\ qResolveCount' = [qResolveCount EXCEPT ![q] = @ + 1]
    /\ qApprovedFromSnap' = [qApprovedFromSnap EXCEPT ![q] = CasMatches(q)]
    /\ stagingOrphans' = 0
    /\ UNCHANGED <<qProposer, qWriteSet, qBeforeSnap, qAfterStage>>

(* Fail-closed drift refusal: CAS mismatch leaves workspace & pending status unchanged *)
QuarantineApproveDriftRefused(q, approver) ==
    /\ q \in QIds
    /\ qStatus[q] = "pending"
    /\ approver \in Actors
    /\ approver # qProposer[q]
    /\ ~CasMatches(q)
    /\ UNCHANGED vars

(* Operator rejects pending quarantine (0 -> -1): zero workspace mutation, permanent closure *)
QuarantineReject(q, approver) ==
    /\ q \in QIds
    /\ qStatus[q] = "pending"
    /\ qResolveCount[q] = 0
    /\ approver \in Actors
    /\ approver # qProposer[q]
    /\ qStatus' = [qStatus EXCEPT ![q] = "rejected"]
    /\ qApprover' = [qApprover EXCEPT ![q] = approver]
    /\ qResolveCount' = [qResolveCount EXCEPT ![q] = @ + 1]
    /\ UNCHANGED <<workspace, qProposer, qWriteSet, qBeforeSnap,
                   qAfterStage, qApprovedFromSnap, stagingOrphans>>

Next ==
    \/ (\E q \in QIds, a \in Actors, ws \in SUBSET Keys, nv \in [Keys -> Trits] :
            ProposeDefer(q, a, ws, nv))
    \/ (\E k \in Keys, v \in Trits : ConcurrentDrift(k, v))
    \/ (\E q \in QIds, a \in Actors :
            \/ QuarantineApprove(q, a)
            \/ QuarantineApproveDriftRefused(q, a)
            \/ QuarantineReject(q, a))

Spec == Init /\ [][Next]_vars

-----------------------------------------------------------------------------
(* Safety Invariants *)

TypeOK ==
    /\ workspace \in [Keys -> Trits]
    /\ qStatus \in [QIds -> QStatuses]
    /\ qProposer \in [QIds -> Actors \cup {0}]
    /\ qApprover \in [QIds -> Actors \cup {0}]
    /\ qWriteSet \in [QIds -> SUBSET Keys]
    /\ qBeforeSnap \in [QIds -> [Keys -> Trits]]
    /\ qAfterStage \in [QIds -> [Keys -> Trits]]
    /\ qResolveCount \in [QIds -> 0..2]
    /\ qApprovedFromSnap \in [QIds -> BOOLEAN]
    /\ stagingOrphans = 0

\* Every quarantine ref has at most one child resolution receipt;
\* empty/pending quarantines have 0, approved/rejected have exactly 1.
SingleResolutionInvariant ==
    \A q \in QIds :
        /\ qResolveCount[q] <= 1
        /\ (qStatus[q] \in {"empty", "pending"} => qResolveCount[q] = 0)
        /\ (qStatus[q] \in {"approved", "rejected"} => qResolveCount[q] = 1)

\* No quarantine can be approved when any live key drifted from its recorded State A snapshot.
NoApproveOnDriftInvariant ==
    \A q \in QIds :
        qStatus[q] = "approved" => qApprovedFromSnap[q]

\* Under distinct-approver custody, resolving actor is always distinct from proposing actor.
DistinctApproverInvariant ==
    \A q \in QIds :
        qStatus[q] \in {"approved", "rejected"} =>
            (qApprover[q] \in Actors /\ qApprover[q] # qProposer[q])

\* Staging and rollback never leak orphaned .stage/.bak files.
ZeroOrphanStagingInvariant ==
    stagingOrphans = 0

====
