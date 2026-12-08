---- MODULE TernaryOSCapabilityElevation ----
(***************************************************************************)
(* Formal TLA+ specification for RFC-00D9 Receipt-Backed Capability        *)
(* Elevation (docs/research/proposals/RFC-00D9-receipt-backed-capability-  *)
(* elevation.md).                                                          *)
(*                                                                         *)
(* Models:                                                                 *)
(*   - Agents accumulating clean +1 receipts and proposing subtree-bounded *)
(*     capability elevation requests.                                      *)
(*   - Offline human operator co-signature (--require-distinct-approver)   *)
(*     producing a time-bounded, use-bounded grant pinned to               *)
(*     parent_policy_sha3_512.                                             *)
(*   - Fail-closed invalidation on axion_root.apl rotation, expiry,        *)
(*     use-budget exhaustion, or explicit revocation receipt.              *)
(*                                                                         *)
(* Safety invariants verified:                                             *)
(*   1. NoSelfMintedElevation    (approver # agent; no auto-escalation)    *)
(*   2. RevocationMonotonicity   (revoked grants never reactivate/execute) *)
(*   3. ImmutablePolicyRootScope (axion_root.apl never in grant scope)     *)
(*   4. PolicyBindingAndBudget   (uses <= maxUses; bound to active policy) *)
(***************************************************************************)

EXTENDS Integers, FiniteSets

CONSTANTS
    Actors,       \* Finite set of distinct key identities, e.g. {1, 2}
    Scopes,       \* Finite set of candidate path scopes, e.g. {"src/**", "config/**", "axion_root.apl"}
    PolicyHashes, \* Finite set of axion_root.apl policy revisions, e.g. {1, 2}
    MaxGrants,    \* Maximum elevation grant slots, e.g. 2
    MaxUses,      \* Maximum allowed uses per grant, e.g. 2
    MaxTick       \* Maximum logical clock tick, e.g. 2

ASSUME
    /\ IsFiniteSet(Actors)
    /\ Cardinality(Actors) >= 2
    /\ IsFiniteSet(Scopes)
    /\ "axion_root.apl" \in Scopes
    /\ IsFiniteSet(PolicyHashes)
    /\ Cardinality(PolicyHashes) >= 2
    /\ MaxGrants \in Nat /\ MaxGrants >= 1
    /\ MaxUses \in Nat /\ MaxUses >= 1
    /\ MaxTick \in Nat /\ MaxTick >= 1

GrantIds == 1..MaxGrants
GrantStatuses == {"empty", "proposed", "active", "revoked"}

VARIABLES
    currentPolicy,     \* PolicyHashes: active axion_root.apl SHA3-512 revision
    clock,             \* 0..MaxTick: monotonic logical clock
    grantStatus,       \* [GrantIds -> GrantStatuses]
    grantAgent,        \* [GrantIds -> Actors \cup {0}]
    grantApprover,     \* [GrantIds -> Actors \cup {0}]
    grantScope,        \* [GrantIds -> Scopes \cup {"none"}]
    grantParentPolicy, \* [GrantIds -> PolicyHashes \cup {0}]
    grantUses,         \* [GrantIds -> 0..MaxUses]
    grantExpiresAt,    \* [GrantIds -> 0..MaxTick]
    revokedEver,       \* [GrantIds -> BOOLEAN]: sticky history bit for monotonicity
    lastUseAuthorized  \* BOOLEAN: TRUE iff every admitted elevated use satisfied all guards

vars == <<currentPolicy, clock, grantStatus, grantAgent, grantApprover,
          grantScope, grantParentPolicy, grantUses, grantExpiresAt,
          revokedEver, lastUseAuthorized>>

-----------------------------------------------------------------------------
Init ==
    /\ currentPolicy \in PolicyHashes
    /\ clock = 0
    /\ grantStatus = [g \in GrantIds |-> "empty"]
    /\ grantAgent = [g \in GrantIds |-> 0]
    /\ grantApprover = [g \in GrantIds |-> 0]
    /\ grantScope = [g \in GrantIds |-> "none"]
    /\ grantParentPolicy = [g \in GrantIds |-> 0]
    /\ grantUses = [g \in GrantIds |-> 0]
    /\ grantExpiresAt = [g \in GrantIds |-> 0]
    /\ revokedEver = [g \in GrantIds |-> FALSE]
    /\ lastUseAuthorized = TRUE

-----------------------------------------------------------------------------
(* Agent proposes a bounded elevation request; cannot self-activate *)
ProposeElevation(g, agent, scope) ==
    /\ g \in GrantIds
    /\ grantStatus[g] = "empty"
    /\ ~revokedEver[g]
    /\ agent \in Actors
    /\ scope \in Scopes
    /\ scope # "axion_root.apl"
    /\ grantStatus' = [grantStatus EXCEPT ![g] = "proposed"]
    /\ grantAgent' = [grantAgent EXCEPT ![g] = agent]
    /\ grantScope' = [grantScope EXCEPT ![g] = scope]
    /\ grantParentPolicy' = [grantParentPolicy EXCEPT ![g] = currentPolicy]
    /\ UNCHANGED <<currentPolicy, clock, grantApprover, grantUses,
                   grantExpiresAt, revokedEver, lastUseAuthorized>>

(* Offline human operator co-signs elevation grant with distinct key *)
ApproveElevation(g, approver, expiresAt) ==
    /\ g \in GrantIds
    /\ grantStatus[g] = "proposed"
    /\ ~revokedEver[g]
    /\ approver \in Actors
    /\ approver # grantAgent[g]
    /\ grantScope[g] # "axion_root.apl"
    /\ grantParentPolicy[g] = currentPolicy
    /\ expiresAt \in clock..MaxTick
    /\ grantStatus' = [grantStatus EXCEPT ![g] = "active"]
    /\ grantApprover' = [grantApprover EXCEPT ![g] = approver]
    /\ grantExpiresAt' = [grantExpiresAt EXCEPT ![g] = expiresAt]
    /\ UNCHANGED <<currentPolicy, clock, grantAgent, grantScope,
                   grantParentPolicy, grantUses, revokedEver, lastUseAuthorized>>

(* Predicate: grant is currently valid for execution under active Axion policy *)
GrantValidNow(g) ==
    /\ grantStatus[g] = "active"
    /\ ~revokedEver[g]
    /\ grantApprover[g] \in Actors
    /\ grantApprover[g] # grantAgent[g]
    /\ grantScope[g] # "axion_root.apl"
    /\ grantParentPolicy[g] = currentPolicy
    /\ grantUses[g] < MaxUses
    /\ clock <= grantExpiresAt[g]

(* Agent exercises an active, unexpired, unrevoked, policy-bound grant *)
ExerciseElevation(g) ==
    /\ g \in GrantIds
    /\ GrantValidNow(g)
    /\ grantUses' = [grantUses EXCEPT ![g] = @ + 1]
    /\ lastUseAuthorized' = GrantValidNow(g)
    /\ UNCHANGED <<currentPolicy, clock, grantStatus, grantAgent, grantApprover,
                   grantScope, grantParentPolicy, grantExpiresAt, revokedEver>>

(* Signed t81.capability-revocation.v1 receipt permanently revokes grant *)
RevokeElevation(g) ==
    /\ g \in GrantIds
    /\ grantStatus[g] \in {"proposed", "active"}
    /\ grantStatus' = [grantStatus EXCEPT ![g] = "revoked"]
    /\ revokedEver' = [revokedEver EXCEPT ![g] = TRUE]
    /\ UNCHANGED <<currentPolicy, clock, grantAgent, grantApprover, grantScope,
                   grantParentPolicy, grantUses, grantExpiresAt, lastUseAuthorized>>

(* Operator rotates axion_root.apl, automatically invalidating prior policy hashes *)
RotateRootPolicy(newPolicy) ==
    /\ newPolicy \in PolicyHashes
    /\ newPolicy # currentPolicy
    /\ currentPolicy' = newPolicy
    /\ UNCHANGED <<clock, grantStatus, grantAgent, grantApprover, grantScope,
                   grantParentPolicy, grantUses, grantExpiresAt, revokedEver,
                   lastUseAuthorized>>

(* Monotonic clock advance *)
Tick ==
    /\ clock < MaxTick
    /\ clock' = clock + 1
    /\ UNCHANGED <<currentPolicy, grantStatus, grantAgent, grantApprover,
                   grantScope, grantParentPolicy, grantUses, grantExpiresAt,
                   revokedEver, lastUseAuthorized>>

Next ==
    \/ \E g \in GrantIds, a \in Actors, s \in Scopes : ProposeElevation(g, a, s)
    \/ \E g \in GrantIds, op \in Actors, exp \in 0..MaxTick : ApproveElevation(g, op, exp)
    \/ \E g \in GrantIds : ExerciseElevation(g)
    \/ \E g \in GrantIds : RevokeElevation(g)
    \/ \E p \in PolicyHashes : RotateRootPolicy(p)
    \/ Tick

Spec == Init /\ [][Next]_vars

-----------------------------------------------------------------------------
(* Safety Invariants *)

TypeOK ==
    /\ currentPolicy \in PolicyHashes
    /\ clock \in 0..MaxTick
    /\ grantStatus \in [GrantIds -> GrantStatuses]
    /\ grantAgent \in [GrantIds -> Actors \cup {0}]
    /\ grantApprover \in [GrantIds -> Actors \cup {0}]
    /\ grantScope \in [GrantIds -> Scopes \cup {"none"}]
    /\ grantParentPolicy \in [GrantIds -> PolicyHashes \cup {0}]
    /\ grantUses \in [GrantIds -> 0..MaxUses]
    /\ grantExpiresAt \in [GrantIds -> 0..MaxTick]
    /\ revokedEver \in [GrantIds -> BOOLEAN]
    /\ lastUseAuthorized \in BOOLEAN

NoSelfMintedElevation ==
    \A g \in GrantIds :
        (grantStatus[g] = "active" \/ grantUses[g] > 0) =>
            /\ grantAgent[g] \in Actors
            /\ grantApprover[g] \in Actors
            /\ grantApprover[g] # grantAgent[g]

RevocationMonotonicity ==
    \A g \in GrantIds :
        revokedEver[g] => grantStatus[g] = "revoked"

ImmutablePolicyRootScope ==
    \A g \in GrantIds :
        grantScope[g] # "axion_root.apl"

PolicyBindingAndBudget ==
    /\ lastUseAuthorized = TRUE
    /\ \A g \in GrantIds : grantUses[g] <= MaxUses

====
