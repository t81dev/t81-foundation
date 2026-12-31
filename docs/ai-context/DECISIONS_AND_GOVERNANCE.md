# T81 Research Continuity — DECISIONS_AND_GOVERNANCE

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 Research Continuity — DECISIONS_AND_GOVERNANCE](#t81-research-continuity-—-decisions_and_governance)
  - [1. Documented Decisions, Contracts and Deferred Questions](#1-documented-decisions-contracts-and-deferred-questions)
    - [1.1 Contract and Planning Inventory (Not a Record of New Acceptance)](#11-contract-and-planning-inventory-not-a-record-of-new-acceptance)
    - [1.2 Rejected, Inconclusive and Deferred Alternatives](#12-rejected-inconclusive-and-deferred-alternatives)
  - [2. Active RFC Status Catalog](#2-active-rfc-status-catalog)
  - [3. Consequential Pull Request Lineage](#3-consequential-pull-request-lineage)
  - [4. Governance Boundaries & Human Authorization Requirements](#4-governance-boundaries-&-human-authorization-requirements)
    - [4.1 Local Prototype vs. Independent Enforcement](#41-local-prototype-vs-independent-enforcement)
    - [4.2 Explicit Human Approval Thresholds](#42-explicit-human-approval-thresholds)
  - [5. Constraints on Automated Research Agents](#5-constraints-on-automated-research-agents)
  - [6. How to Amend or Supersede Documented Decisions](#6-how-to-amend-or-supersede-documented-decisions)
  - [7. Dated governance and PR disposition addendum — 2026-10-29](#7-dated-governance-and-pr-disposition-addendum-—-2026-10-29)
  - [8. Operational governance and publication boundaries — 2026-10-31](#8-operational-governance-and-publication-boundaries-—-2026-10-31)
  - [2026-10-31 authorization clarification](#2026-10-31-authorization-clarification)
  - [2026-11-01 AIOPT M2 — question separation, not authorization](#2026-11-01-aiopt-m2-—-question-separation-not-authorization)
  - [9. Dated governance and CPA program disposition — 2026-11-05](#9-dated-governance-and-cpa-program-disposition-—-2026-11-05)
    - [Maintainer Decision Boundaries](#maintainer-decision-boundaries)
  - [10. Pending TISC semantic authority decision — 2026-11-05](#10-pending-tisc-semantic-authority-decision-—-2026-11-05)
  - [11. Neural-Symbolic Boundary Invariant (`DEC-004`) — 2026-11-26](#11-neural-symbolic-boundary-invariant-`dec-004`-—-2026-11-26)
  - [12. Holds Reevaluation (`#913`), Freeze Pins (`v2.3.1`) & Self-Hosting Branch Boundary (Merged via `#925`) — 2026-11-30](#12-holds-reevaluation-`#913`-freeze-pins-`v231`-&-self-hosting-branch-boundary-merged-via-`#925`-—-2026-11-30)
  - [13. AI-context hygiene addendum — 2026-12-13](#13-ai-context-hygiene-addendum-—-2026-12-13)
  - [14. `v4.0.0` maintenance decisions on PR `#993` — 2026-12-29](#14-`v400`-maintenance-decisions-on-pr-`#993`-—-2026-12-29)
  - [15. Post-`#993` maintenance — 2026-12-29](#15-post-`#993`-maintenance-—-2026-12-29)
  - [16. Post-`#997` and `fix/eval-correctness` decisions — 2026-12-30](#16-post-`#997`-and-`fixeval-correctness`-decisions-—-2026-12-30)

<!-- T81-TOC:END -->


**Document ID:** `docs/ai-context/DECISIONS_AND_GOVERNANCE.md`
**Version:** 1.1.4 · **Last Reviewed:** 2026-12-30
**Source Snapshot:** `origin/main` at `56ec261d6` (PR `#997`; tag `v4.0.0` remains `d9d27885`). See §16 for the 2026-12-30 addendum. The decision table below is a continuity inventory. `v4.0.0` recorded the substrate/ecosystem boundary in [`SUBSTRATE_ECOSYSTEM_BOUNDARY.md`](../architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md) and locked `t81.eval-packet-verify.v1` without lifting holds. Accepted `RFC-00D8` / `RFC-00D9` remain in `spec/rfcs/`. See §13–§15 for earlier 2026-12 addenda.
**Status:** Non-normative decision and RFC-status index; does not grant acceptance, merge or activation authority

---

## 1. Documented Decisions, Contracts and Deferred Questions

### 1.1 Contract and Planning Inventory (Not a Record of New Acceptance)

The AD identifiers below are continuity-index labels, not substitutes for formal acceptance records. A draft RFC remains draft even when a partial implementation or reference example exists.

| Index ID | Domain | Evidence-bounded posture | Source |
| :--- | :--- | :--- | :--- |
| **AD-001** | **DAIOS Target Architecture** | [RFC-00D2](../../spec/rfcs/RFC-00D2-daios-target-architecture-and-sequencing.md) is **draft/informational**. Its six layers guide sequencing (*design ahead, implement behind proof*); no broader interface is accepted by this index. | [RFC-00D2](../../spec/rfcs/RFC-00D2-daios-target-architecture-and-sequencing.md) |
| **AD-002** | **Deterministic Math** | [RFC-0030](../../spec/rfcs/RFC-0030-deterministic-math-subsystem.md) is **Accepted** as a specification. This does not independently certify all CORDIC functions or universal bit-exact replay across hosts. | [RFC-0030](../../spec/rfcs/RFC-0030-deterministic-math-subsystem.md) |
| **AD-003** | **CanonFS Interchange** | [RFC-00D1](../../spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md) v1 JSON interchange contract is **Accepted** (2026-12-06, `#948`); archive/bundle export, symlink interchange, and live-sync remain out-of-scope for v1. | [RFC-00D1](../../spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md) |
| **AD-004** | **Bounded AI OS-Object Family** | Preserve the documented admitted compositions `assess-fixed`, `route-fixed`, and `classify-fixed` under their exact baseline contracts. No fourth composition is authorized here. | [Stable baseline contract](../reference/STABLE_BASELINE_CONTRACT.md) |
| **AD-005** | **Detached Accountable Evidence** | [RFC-00D4](../../spec/rfcs/RFC-00D4-accountable-decision-bundle.md) is **Accepted** (native C++23 RFC 8032 Ed25519 + `verify_dag`). Additive PQC agility (`t81.sig-envelope.v1`, OpenSSL 3.5+ / `liboqs` `ML-DSA-65` target for `v2.5.0`) remains **Draft / non-blocking** in [`RFC-00D4-PQC-crypto-agility-addendum.md`](../research/proposals/RFC-00D4-PQC-crypto-agility-addendum.md). | [RFC-00D4](../../spec/rfcs/RFC-00D4-accountable-decision-bundle.md); [`RFC-00D4-PQC`](../research/proposals/RFC-00D4-PQC-crypto-agility-addendum.md) |

---

### 1.2 Rejected, Inconclusive and Deferred Alternatives

| Decision ID | Alternative / Proposal | Disposition | Rationale & Evidence |
| :--- | :--- | :--- | :--- |
| **RD-001** | **Software CPU Ternary ALU Acceleration** | **REJECTED & FROZEN (STOP)** | Benchmark `t81_radix_comparison` proved software tryte addition is $10.6\times$ slower than native binary ALU addition. CPU software ternary math is frozen. |
| **RD-002** | **Software SWAR SIMD MatVec Speedup** | **REJECTED for Execution Speed** | Benchmark `t81_packed_ternary_matvec` proved SIMD bit-shuffle decode instruction tax limits speed to $75.3\%$ of INT8 AVX2 in cache. Retained solely for storage compression. |
| **RD-003** | **Custom VM Requirement for Accountable Evidence** | **SUPERSEDED for H07 regime claim — Protocol 001 still NOT READY** | The local [precursor](../../examples/governance/accountable-computation/REPORT.md) remains incomplete vs Baseline-X. Separately, `#906` closed **H07** as **`PARTIALLY SUPPORTED (REGIME-BOUNDED)`** against Wasmtime+OPA on Apple M2 arm64. That closure does not activate Protocol 001 or prove custom-VM necessity in every regime. |
| **RD-004** | **Commercial Desktop OS & Silicon Hardware Scope** | **DEFERRED / OUT OF SCOPE** | T81 is a hypothesis-driven research platform. Bare-metal kernel / TernaryOS ambitions are deferred until Layers 1–4 are stabilized. |

---

## 2. Active RFC Status Catalog

| RFC Identifier | Title | Current Status | Key Impact |
| :--- | :--- | :--- | :--- |
| [**RFC-0030**](../../spec/rfcs/RFC-0030-deterministic-math-subsystem.md) | Deterministic Soft-Float Trigonometry (CORDIC) | **Accepted** | Enables bit-exact cross-platform float determinism across x86_64, ARM64, and WASM. |
| [**RFC-00D0**](../../spec/rfcs/RFC-00D0-base81-aware-tcp-ip-stack.md) | Base-81 Aware TCP/IP Stack | **Draft / Design-Led** | Conceptual networking layer; restricted to narrow resolver prototypes. |
| [**RFC-00D1**](../../spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md) | CanonFS Foreign File System Interchange | **Accepted (v1 JSON, 2026-12-06)** | Normative `canonfs import`/`export` v1 JSON schemas, `host-file`/`host-directory`, fail-closed `symlink_not_supported`, and 4 built-in profiles + conjunctive policy files. |
| [**RFC-00D2**](../../spec/rfcs/RFC-00D2-daios-target-architecture-and-sequencing.md) | DAIOS Target Architecture & Sequencing | **Draft / Informational** | Target map and sequencing discipline; not an accepted runtime contract. |
| [**RFC-00D4**](../../spec/rfcs/RFC-00D4-accountable-decision-bundle.md) | Accountable Decision Bundle & Detached Evidence Verification | **Accepted** | Native C++23 RFC 8032 Ed25519 receipt bundles & multi-agent `verify_dag` (`t81 receipt export/inspect/approve/reject`); PQC agility addendum (`RFC-00D4-PQC`) is Draft. |
| [**RFC-00D6**](../../spec/rfcs/RFC-00D6-versioned-tisc-state-transition-contract.md) | Versioned TISC State-Transition Contract | **Accepted** | Preserves frozen `TISC v1.9.0` (`0–173` core) and `tisc-cpa-v1.0` profile. |
| [**RFC-00D8**](../../spec/rfcs/RFC-00D8-mcp-compact-envelope.md) | MCP Compact Envelope | **Accepted** | 17-tool native C++ MCP compact JSON-RPC framing; verified by `test_native_mcp.py` / agent-synthesis gate. |
| [**RFC-00D9**](../../spec/rfcs/RFC-00D9-receipt-backed-capability-elevation.md) | Receipt-Backed Capability Elevation | **Accepted** | Offline Ed25519 elevation grant/revoke/verify + ledger `max_uses`; TLC `TernaryOSCapabilityElevation.tla`. |
| [**RFC-00E1**](../../spec/rfcs/RFC-00E1-balanced-ternary-multi-precision-arithmetic-contract.md) | Balanced-Ternary Multi-Precision Arithmetic Evaluation Contract | **Accepted (2026-12-02)** | Ratified for `EXP-SCG08-01`; Option A closed (`H02-A` Supported, `H02` software limbs Falsified); Option B unauthorized. |

---

## 3. Consequential Pull Request Lineage

| PR Number | Title / Objective | Impact / Outcome |
| :--- | :--- | :--- |
| **PR #551** | CanonFS Identity Experiment | Implemented content-addressed hash verification for storage objects. |
| **PR #552** | Integer Provenance Tracking | Bound numeric inputs to immutable CanonFS provenance chains. |
| **PR #553** | Representation & Conversion RFC | Formalized bit/trit conversion contracts and mathematical bounds. |
| **PR #554** | Witness Revocation Mechanism | Added HMAC witness revocation receipts to policy log streams. |
| **PR #560** | Witness Corrective Hardening | Addressed snapshot rollback vulnerabilities in SQLite witness stores. |
| **PR #561** | Foundation Phase 2 Advancement | Advanced core runtime interfaces towards DCP determinism targets. |
| **PR #565 / #566** | Governance Validation & Protocol 001 | Under review; CodeQL passed; marked NOT READY pending evidence gates. |
| **PR #993** | CI repairs, substrate kit, and repository refresh | **Merged** (2026-12-29, `24742f65f`); see §14. |
| **PRs #995–#997** | CI runner pressure, agent friction + 3D dashboard, governed TernaryOS CLI | **Merged** (2026-12-30, `56ec261d6`); see §16. |
| **PRs #632–#637** | EXP-T81-COMP3-01 protocol/harness revisions | **Open/unmerged at this snapshot**, with divergent protocol blobs and incomplete acceptance. #634 head `21095d65cc0c849f5a6f2599a962cbce032b5cea`; #635 `b37005ceda6a3f4349ec9027b2a9be84ea176aa9`; #637 `1a71733cdd266a34a174d13185c78e5b6a07c68e`. Do not infer a frozen approved protocol from PR titles. |

---

## 4. Governance Boundaries & Human Authorization Requirements

### 4.1 Local Prototype vs. Independent Enforcement
- **Local Prototype:** Running T81 binaries, unit tests, or CTest scripts locally demonstrates software behavior; it does NOT constitute independent security certification or activated production governance.
- **Independent Enforcement:** Separate human authorization, accepted contracts, trustworthy CI enforcement and independently verifiable receipts would be required for activation. Draft [RFC-00D4](../../spec/rfcs/RFC-00D4-accountable-decision-bundle.md) does not itself activate cryptographic or multi-party controls.

### 4.2 Explicit Human Approval Thresholds
Automated agents (Jules, Codex, Claude, etc.) must seek explicit human authorization before:
1. Modifying accepted RFC documents in `spec/rfcs/`.
2. Altering canonical hypothesis definitions (H01–H08) in `HYPOTHESIS_REGISTER_v1.json`.
3. Promoting draft RFCs to accepted status.
4. Widening the scope of the protected bounded AI OS-object family.
5. Modifying CI enforcement scripts in `scripts/governance/` or `.github/workflows/`.

---

## 5. Constraints on Automated Research Agents

1. **Read-Only Posture Towards Historical Evidence:** Never delete, overwrite, or re-write historical negative results, failed tests, or archived CWEB reports.
2. **No Unbacked Claims:** Every assertion of performance or capability must cite an exact source path, commit SHA, and test command.
3. **Strict Codebase Verification:** Before declaring a plan step complete, verify file state using read-only tools (`read_file`, `list_files`).
4. **Preserve CI Formatting:** Run `clang-format-18 -i` on any modified C/C++ source or header files before submitting changes.

---

## 6. How to Amend or Supersede Documented Decisions

To amend or supersede a formally accepted architectural decision without erasing historical lineage (the draft index above is not itself an acceptance record):
1. **Never Delete:** Do not erase or overwrite the original decision entry in `DECISIONS_AND_GOVERNANCE.md`.
2. **Mark Superseded:** Change the status of the former decision to `SUPERSEDED BY AD-XXX` or `REVISED`.
3. **Create New Entry:** Record the new decision with a distinct ID, citing the empirical evidence, benchmark result, or accepted RFC that justified the change.


---

## 7. Dated governance and PR disposition addendum — 2026-10-29

**Scope:** This is a non-normative status correction, **not** a new accepted decision, governance activation, or authorization to merge. Historical PR-lineage statements above remain as dated source claims; this section is the more recent checked operational status.

| Subject | Rechecked disposition | Evidentiary limit |
| :--- | :--- | :--- |
| CMP3 #632 | Closed unmerged as exact document duplicate of #633 | File-level identity only; #633 remains open. |
| CMP3 #635 | Closed unmerged; original protocol preserved byte-identically on `main` | Preservation does not confer protocol approval. |
| CMP3 #636 | Closed unmerged as obsolete unexecuted prototype | No benchmark performance inferred. |
| CMP3 #637 | Closed unmerged as integrated/superseded | 80 of 83 changed paths match `main` by Git blob; three paths have different newer versions. |
| CMP3 #633, #634 | Open, distinct historical protocol versions | Do not assume their exact contents are preserved elsewhere. |
| CMP3 #642–#644 | Merged corrective lineage | Integration does not grant PMU/trusted-runner measurement authorization. |
| Governance #574–#577 | Open stacked correction sequence | #574 hosted Foundation CI failed; #577 complete required-gate success not established. |
| Governance #578–#580 | Open investigation/preparation stack | #580 typed contract and RFC-0057 remain draft/inactive. |
| Governance #617 | Open read-only acceptance audit | Author receipts: 18/27 pass, 9/27 fail; NOT ACCEPTED. |
| Governance #622 | Open V01 regression proposal | Nonmergeable at review; no automatic rebase or root allowlist widening. |
| Skill-policy #614 | Open draft | Ubuntu argument-boundary job passed; macOS job cancelled; workflow conclusion failure. |

**Maintainer decision boundary:** The nine reported governance failures include unresolved authority questions (root layout, API lock and RFC status). No AI agent may resolve them by silently changing expected outputs, weakening validators, changing protected branch rules, or treating a draft as accepted. A new independently executed 27-command inventory on the exact #577 cumulative head, plus full hosted CI and CodeQL evidence, is the next verification gate. The source of the historical 18/9 count is [#617](https://github.com/t81dev/t81-foundation/pull/617), not an independent rerun in this addendum.

**Operational change discipline:** For administrative PR cleanup, close only after verified content-level supersession and a reasoned public comment; closure is not a merge or scientific acceptance. No unattended GitHub Actions triage automation is authorized. Preserve append-only history, raw negative evidence, and exact approval boundaries.

---

## 8. Operational governance and publication boundaries — 2026-10-31

**Checked main:** `f775680aba7db200691c0f4e2a3174b0e7e51581`. All entries below are *current-state observations*, not newly accepted decisions. Preserve the older dated record above.

| Workstream | Checked or reported status | Maintainer gate |
| :--- | :--- | :--- |
| Archaeology [#651](https://github.com/t81dev/t81-foundation/pull/651) | Open, unmerged; head `caf9b3fc`; original inventory and unresolved scientific provenance | Avoid merging #651 alongside replacement #653 as duplicate independent authority. |
| Correction [#653](https://github.com/t81dev/t81-foundation/pull/653) | Open, unmerged; head `2229abf2`; CLM-003 still contains universal-negative wording at the inspected head | Require H04-R02 semantic correction, no unpinned Tier A, deterministic regeneration, independent regression review before disposition. |
| Original ADM-2 [#652](https://github.com/t81dev/t81-foundation/pull/652) | Open, unmerged; head `e2e5a25b`; combined maintenance/header-isolation history | Retain for historical traceability; do not merge the combined candidate. |
| Local ADM-2 candidate A | Codex reports `repair/adm2-baseline@0c22ac3`; not remotely published | Independent ancestry/diff and Linux/Windows/CI checks before integration. |
| Local ADM-2 candidate B | Codex reports `repair/adm2-m1@826887b`; stacked after A, not remotely published | Preserve compiler-versus-operational distinction; no engine activation. |
| Governance [#649](https://github.com/t81dev/t81-foundation/pull/649) | Draft, unmerged; head `3a28eae9` | Separate governance review; no check relaxation or automatic activation. |
| SDK proposal [#650](https://github.com/t81dev/t81-foundation/pull/650) | Draft, unmerged; head `137faac2` | No SDK version, RFC-00E9 acceptance or API-lock change without authorization. |

**Known reproduced-on-author-host diagnostics (Codex report, not independently rerun here):** Existing API lock checks fail on pinned baseline, A and B with version 1.9.1 versus 1.9.0 and digest mismatch; architecture-target discovery misses ten documented targets on all three. The inference worker fails to process a queued request in its reported diagnostic. Do not repair these through unrelated validator changes or include the runtime worker fixes in the ADM-2 M1 header-isolation scope.

**Autonomous AI optimization governance proposal (not accepted):** AI may investigate alternate algorithms/backend implementations with pinned experiments and deterministic equivalence checks under accepted RFC-0042–0049 and RFC-0051; changing normative semantics, stable APIs, protected checks, policy enforcement, or published evidence remains a separately approved architectural proposal. A future AI optimization protocol is **idea-stage only**, not an accepted RFC or operational self-modification authority. Experiments never auto-promote to integrated contracts.

---

## 2026-10-31 authorization clarification

Reported local ADM-2 candidates (`0c22ac323484e37cc85f95201bd4dc01729dedb4` and `826887b40c62de9c6c903f319bbfbe905baa9911`) are **not** evidence of acceptance, activation, merge or release. Selected local macOS ARM64 tests cannot authorize an expanded runtime contract. Reconcile actual GitHub PR heads, accepted RFCs, explicit maintainer decisions, and independent CI before promoting any claim. Previously recorded CMP3 approvals and blockers remain scoped to their own dated artifacts.

---

## 2026-11-01 AIOPT M2 — question separation, not authorization

**Decision posture:** `M2_RESEARCH_QUESTION_REFINEMENT_REQUIRED`. [#671](https://github.com/t81dev/t81-foundation/pull/671) records a *proposed* division into S (adaptive software format selection), A (algorithm routing), and T (ternary-specific attribution). T remains the central long-horizon research objective. A gain in S or A is not proof of T; binary two-bit encoding of three states does not isolate ternary physical benefit. The polynomial design in [#672](https://github.com/t81dev/t81-foundation/pull/672) is unaccepted. [#673](https://github.com/t81dev/t81-foundation/pull/673) has seven P1 protocol acceptance blockers, and [#674](https://github.com/t81dev/t81-foundation/pull/674) is adversarial critique, not authorization.

**No authority transferred:** Updating these documents or accepting review commentary does not accept M1, select B/C, freeze M2, authorize correctness implementation or measurement, merge PRs, modify protected governance, or establish deployment. An explicit maintainer research selection, independently accepted preregistration and separate commit-scoped execution approval remain necessary.

---

## 9. Dated governance and CPA program disposition — 2026-11-05

**Scope:** Non-normative operational addendum recording the status of the Cross-Profile Architecture (CPA) program, PR #709, and associated experimental branches.

| Subject | Checked or recorded status | Governance & evidentiary boundary |
| :--- | :--- | :--- |
| **CPA-001** | Historical architectural & experimental assessment | Archived proposal and assessment; no implementation. |
| **CPA-002** | Opcode conformance matrix test repair (`archive/records/audits/T81_CPA_002_OPCODE_CONFORMANCE.md`) | Head `55223cb` on branch `origin/fix/t81-cpa-002-opcode-conformance` (base `803075e9f7e36ed4b5318a8d2ddaacf62ae0a7e4`). Corrects `tisc_opcode_matrix_test.cpp` under `NDEBUG`. Retains undefined opcodes 221–223 and 247–255 without modifying opcode definitions or decoder. |
| **CPA-003** | Oracle verification and artifact freeze (`experiments/cpa004/evidence/acceptance/CPA003-README.md`) | 351-byte canonical program (SHA-256 `b0649777...`), independent Python integer/truncation oracle, 25 observation boundaries, 17-opcode subset. |
| **CPA-004** | Dual-profile acceptance report and raw evidence (`experiments/cpa004/README.md`) | Committed on branch `origin/experiment/cpa004-freestanding` (commit `b803bf916a1b1e44129f3a07abf96fa6103c51fc` on base `803075e9f7e36ed4b5318a8d2ddaacf62ae0a7e4`). Demonstrates bit-exact agreement between 3 hosted T81VM runs and 3 bare-metal AArch64 QEMU boots post-`ExitBootServices` at all 25 observation boundaries. Opt-in CMake flag `T81_BUILD_CPA004_EXPERIMENT=OFF` by default. |
| **CPA-005** | Integration baseline and review tree | Pinned on branch `origin/experiment/cpa005-integration-base` (commit `f7e089590020508077607580da271b6570fa8f60`, integrated tree `70734fd5bcfe06978cea13b4d2d595d4dda71a12`) on main base `ea6d031a8117341fe03013cc9d5473de1b07727d`. Replays verified CPA004 binaries against baseline and establishes review baseline without merge commit. |
| **PR #709** | Open draft PR (unmerged) | Head `b803bf916a1b1e44129f3a07abf96fa6103c51fc` (`experiment/cpa004-freestanding`). Base is main `ea6d031a8117341fe03013cc9d5473de1b07727d`. Unmerged draft; must not be claimed as merged. |
| **PR #707** | Open unmerged PR | Contains CPA-002 test repairs and audit report on base `803075e9f7e36ed4b5318a8d2ddaacf62ae0a7e4`. |

### Maintainer Decision Boundaries
1. **Scope Boundary Enforcement:** CPA-004 acceptance is explicitly bounded to the admitted 17-opcode profile on the 351-byte canonical program under static limits (64 steps, 81 registers, 1,563 memory words). It does not grant full ISA conformance, full OS certification, or general arbitrary-program execution.
2. **Preservation of Normative Conflicts:** The four identified discrepancies (memory operands, branch operands, TXor difference vs sum label, opcode inventories) must remain documented in architecture records. They must not be silently resolved or normalized without explicit maintainer RFC adoption.
3. **Research vs Activation:** Demonstrating that T81 is a working, implemented architecture with dual execution profiles provides research foundation (Track F) to support Track R. It does **not** authorize production activation or constitute proof of ternary performance advantage.

---

## 10. Pending TISC semantic authority decision — 2026-11-05

**Status: PROPOSED / NOT ACCEPTED.** Codex ISA-001 finished a read-only reconciliation audit with disposition **READY FOR MAINTAINER DECISION**. The maintainer has not thereby accepted a breaking semantic change. No tracked implementation, normative specification, branch, CPA artifact, or governance rule was modified by the audit.

**Decision requested:** (1) adopt a new explicitly versioned authoritative TISC profile using the existing normative specification's register-indirect Load/Store and FLAGS-based conditional branching with register-derived targets; (2) specify scalar TXor as `wrap3(lhs - rhs)`, including coercion, tag and flag rules; (3) preserve frozen core byte assignments 0–173 and reconcile extension conflicts, including TVecSub and SWAR, against accepted RFCs; (4) retain current CPA-003–006 implemented semantics as a pinned historical experimental profile, without silently changing the meaning of identical raw 13-byte binaries. These are **audit recommendations only**; approving the direction does not yet authorize implementation.

**Authority and compatibility:** Main `spec/tisc-spec.md` identifies itself as normative, but opcode reference text within `/spec` contradicts it. Apply [spec drift policy](../governance/SPEC_DRIFT_POLICY.md) and [freeze enforcement](../governance/FREEZE_ENFORCEMENT.md). Changing memory/branch state transitions is a breaking-change/RFC question, even if framed as correcting implementation. No compiler, LLVM/MLIR, VM, freestanding evaluator, or existing binary may silently switch profiles. Artifact-bound explicit profile selection is required because the 13-byte instruction encoding has no semantic-version field.

**Integration gate:** PR #710 is merged only into `experiment/cpa005-integration-base` (result `514fa17cf5629a7aea9ebb1b035f01f3ef7687f3`), carrying CPA-004 content plus CPA-006 additions. PR #709 remains open draft, PR #707 remains open. Integrate a single cumulative CPA-004/006 candidate if subsequently authorized; avoid double-applying #709 and the cumulative branch. Review #707 independently. No merge or production activation is authorized by this document.

**Next decision record:** A separate versioned TISC state-transition RFC must specify exact operand roles, target units, predicate flags, tags, PC progression, fault ordering, opcode admission and migration rules; obtain explicit maintainer approval before code changes. Preserve historical CPA evidence, negative controls and source identities unchanged. This non-normative index is not itself an RFC or acceptance record.

---

## 11. Neural-Symbolic Boundary Invariant (`DEC-004`) — 2026-11-26

**Status:** Active Design Invariant (Non-Normative Governance Boundary for Horizon D; does not claim neural OS subsystems are implemented or authorize production deployment).  
**Reference Blueprint:** [`docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md`](../architecture/AI_OS_STRATIFIED_BLUEPRINT.md)

To prevent architectural drift as T81 explores Horizon D (Stratified Neural-Symbolic AI OS), all contributors and automated agents are bound by three non-negotiable boundary rules:

1. **Neural ≠ Stochastic:** A neural or learned forward pass is not automatically non-deterministic, nor is it automatically bit-exact. Pinned-weight integer/ternary forward passes verified under deterministic kernels may declare `reproducibility_class: "deterministic"`, whereas sampled, floating-point-nondeterministic, or external-endpoint models must declare `"seeded_probabilistic"` or `"external_probabilistic"`. Every plane crossing must explicitly record its `reproducibility_class`.
2. **Strict Non-Authority (Advisory-Only Plane 2):** Learned/neural OS subsystems operate exclusively in **Plane 2** as advisory proposers (e.g., dispatch hints, prefetch/eviction hints, anomaly scores, candidate adapter deltas). They have **zero direct commit authority** and can never bypass **Plane 3** reconciliation (`Axion` `.apl` policy gate, `t81.diff_check`, `tx_commit`) to mutate `CanonFS`, `axion_root.apl`, or committed enclave state directly.
3. **Mandatory Deterministic Fallback:** Every Plane 2 neural OS helper must ship alongside a compiled, zero-dependency deterministic fallback path in **Planes 3/0**. If the helper abstains (`0`), fails, exceeds its `< 100 MB` resident footprint cap, or is unavailable, execution must deterministically fall back to the verified Plane 3/0 path with bit-exact `State A → State C` parity and zero orphan files.

---

## 12. Holds Reevaluation (`#913`), Freeze Pins (`v2.3.1`) & Self-Hosting Branch Boundary (Merged via `#925`) — 2026-11-30

**Status:** Non-normative governance observation addendum originally recorded at `origin/main@356a3678c` (`#921`) and `cursor/self-hosting-ternary-ai@4aa043730` + working tree (pre-merge pin). Grants no merge, release, RFC acceptance, or experiment-activation authority.

**Correction (post-`#925`):** The branch above was merged to `main` via [#925](https://github.com/t81dev/t81-foundation/pull/925) (merge commit `fc1c8800b`, branch deleted). Historical references to that pre-merge pin are superseded by `fc1c8800b`. Merge does not change this addendum's authority boundaries: no hold, freeze, or activation status changes.

1. **Freeze & Packaging Pins (`#913` / `#917` / `#925`):** `TISC v1.9.0` (`209` opcodes, `54` KernelCall ordinals) and `docs/governance/PUBLIC_API_LOCK.json` `v2.3.1` remain intact (`git diff include/` empty across `#925`). `pyproject.toml` specifies `2.3.1`; because the `v2.3.1` git tag has not been pushed, PyPI still serves `t81==2.3.0`.
2. **RFC Status Boundaries (`docs/reference/rfcs/README.md`, `spec/rfcs/index.md`):** Accepted `RFC-00D4` remains distinct from its draft two-agent companion profile [`docs/reference/rfcs/RFC-00D4-agent-receipt-handoff.md`](../reference/rfcs/RFC-00D4-agent-receipt-handoff.md). **Correction (2026-12-13):** the 2026-11-30 statement that `RFC-00D8` had “no accepted `spec/rfcs` entry” is historical; `RFC-00D8` and `RFC-00D9` were later accepted and are listed in §2 above. Do not treat the 2026-11-30 wording as live RFC status.
3. **Hold Reevaluation Preserved Intact (`archive/records/audits/2026-11-29-hold-reevaluation/`):** The 2026-11-29 packet left every execution block in place. **Live disposition (2026-12-13, no lift):** `F01` M1–M6 retired `STOP`; `SCG-08` Option A closed / Option B unauthorized; `H01`/10A `BLOCKED`; `AXION-AI-001` archived/inactive (`#789`–`#791` closed); `T81-AIOPT-001` M2 retired/`EXECUTION_BLOCKED`; `DEC-004` Horizon D planned-only. Older “Gate 2 NO-GO” and “HD01–HD06 open” phrases in dated overlays are historical wording, not the current hold ledger.
4. **Self-Hosting Loop Governance Guardrail (`cursor/self-hosting-ternary-ai`, merged via `#925`):** The Sprint 1–3 self-hosting prototype executes purely inside ephemeral/staged verification (`t81.verify_subgraph` + `t81.tx_commit` enforcing `require-prog-sha3-512:`, `sbdr_path` `K* = 0`, and immutable `axion_root.apl` protection). It cannot modify frozen `include/` headers, `axion_root.apl`, or governance state, and any follow-on changes continue to require maintainer review and CI qualification before integration.

---

## 13. AI-context hygiene addendum — 2026-12-13

**Authority:** Non-normative continuity hygiene on branch `fix/spin-substrate-next` @ `239a4d77`. Grants no merge, release, hold lift, RFC acceptance, or experiment authorization.

1. **Factual corrections applied:** TISC opcode count in `RESEARCH_IDENTITY.md` corrected to **209**; `RFC-00D8`/`RFC-00D9` listed as Accepted in §2; RFC-00D1 v1 described as Accepted with explicit out-of-scope remainder; H07 identity summary aligned to the closed `#906` regime-bounded disposition.
2. **Hold wording:** Prefer the retired/parked classification from `docs/BUILDABLE_NEXT_STEPS.md` over older “open/NO-GO” banner fragments when they conflict.
3. **Operational next actions:** Oct/Nov “H04/CMP3 reconciliation” instructions in `BOOTSTRAP.md` and `ACTIVE_RESEARCH_HANDOFF.md` §4 are demoted as dated history. The next gate at that date was recorded in `CURRENT_STATE.json` view `2026-12-13-ai-context-hygiene`; the live next gate is the `selected_view`.
4. **Not changed:** `TISC v1.9.0`, `PUBLIC_API_LOCK.json` `4.0.0`, hypothesis identities H01–H08, and all historical negative evidence.

---

## 14. `v4.0.0` maintenance decisions on PR `#993` — 2026-12-29

**Authority:** Non-normative record of choices merged to `main` as `24742f65f` through PR `#993`. No RFC was accepted and no hold was lifted.

1. **Supported versions:** `v4.x` is active, `v3.x` receives security fixes only, and versions before `v3.0` are unsupported ([`SECURITY.md`](../../SECURITY.md), [`VERSIONING.md`](../reference/VERSIONING.md)).
2. **Governance classes:** The native MCP control plane, Ed25519 receipts, provider governance, Python SDK, and CLI are classified Governed non-DCP in [`GOVERNANCE_SURFACE_REGISTER.md`](../governance/GOVERNANCE_SURFACE_REGISTER.md).
3. **Dependency firewall:** The seven recorded violations were fixed in code. The waiver table stays empty ([`DEPENDENCY_FIREWALL.md`](../architecture/DEPENDENCY_FIREWALL.md)).
4. **Hardening backlog:** DOC-02 and RFC-00D1-H1 are closed. CI-04 stays open with a 2027-01-31 target ([`HARDENING_BACKLOG.md`](../status/HARDENING_BACKLOG.md)).
5. **`T81BigInt::str()`:** The frozen function is unchanged. Internal callers use `runtime/src/core/canonical_bigint_str.hpp`. Changing `str()` waits for a governed major API version bump.
6. **AI Experiments CI:** The workflow runs the AI checks that exist on this tree. Stale status docs fail only for changes under `research/experimental/ai/` ([`CI_WORKFLOW_CONFIRMATION.md`](../status/CI_WORKFLOW_CONFIRMATION.md)).
7. **Research continuity:** `docs/research/HUMAN_AI_RESEARCH_INITIATIVE.md` quotes the current H07 register entry, and the Research Commons workflow runs `tests/python/test_initiative_reconciliation.py`.

Full status review: [T81_STATUS_2026-12-29_V400_MAINTENANCE.md](history/T81_STATUS_2026-12-29_V400_MAINTENANCE.md).

## 15. Post-`#993` maintenance — 2026-12-29

**Authority:** Non-normative record of choices on `fix/ci-runner-pressure`. No RFC was accepted and no hold was lifted.

1. **Overlapping PRs:** `#991`, `#992`, `#956`, and `#986` were closed after `#993` merged.
2. **Dependabot:** The updates from `#987`, `#990`, and `#994` are combined into one change.
3. **CI runners:** Superseded pull request runs are cancelled. A missing runner still fails its workflow.
4. **PR `#983`:** Only the golden consumer loop and the `t81.discrete_process` Dual-Rail reference are carried forward. The general discrete-math library and the Plane 2 scaffold stay out of the shipped package under the `v4.0.0` substrate boundary and `DEC-004`.

Full status review: [T81_STATUS_2026-12-29_POST_PR993.md](history/T81_STATUS_2026-12-29_POST_PR993.md).

---

## 16. Post-`#997` and `fix/eval-correctness` decisions — 2026-12-30

**Authority:** Non-normative record of choices merged to `main` (`56ec261d6` through `#995`–`#997`) and staged on unmerged branch `fix/eval-correctness` (`bdd7b4541`). No RFC was accepted and no hold was lifted.

1. **TernaryOS CLI (`#997`):** Merged on `origin/main` as an experimental, governed, scriptable CLI (`t81 ternaryos`); guest tensor/float/fraction support and signed TernaryOS receipts remain deferred.
2. **Opt-in external inference runners (`#1000`, `#1002` on `fix/eval-correctness`):** `T81_ENABLE_LLAMA_CPP` and `T81_ENABLE_ONNX_RUNTIME` remain `OFF` by default; default builds stay self-contained and fail-closed.
3. **Local-only HF intake (`#999`, `#1003` on `fix/eval-correctness`):** `t81 model resolve-hf` resolves local Hugging Face hub cache snapshots only (zero network access).
4. **Dual-Rail AVX-512 (`#1004` for `#555` on `fix/eval-correctness`):** Implemented under governed non-DCP boundaries; frozen `include/t81/**` headers and `TISC v1.9.0` are unchanged.
5. **CI-04:** Stays open pending several clean nightly `T81 Foundation CI` runs on `main`.

Full status review: [T81_STATUS_2026-12-30_POST_PR997.md](history/T81_STATUS_2026-12-30_POST_PR997.md).
