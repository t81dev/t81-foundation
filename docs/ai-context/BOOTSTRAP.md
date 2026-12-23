> **Latest orientation — 2026-12-13 (AI-context hygiene on `fix/spin-substrate-next`):** Branch HEAD `239a4d77` is 4 commits ahead of `origin/main` `b9dfa53e` (airlock/spin CLI truth, model-import sealing, airlock-consumer link, opcode/device-probe fix). Tag `v4.0.0` at `d9d27885` remains published; locks stay `4.0.0`; PyPI still serves `t81==4.0.0` until a later tag. Live holds: `F01` retired STOP; `SCG-08` Option A closed / Option B unauthorized; `H01`/10A BLOCKED; `AXION-AI-001` archived; `AIOPT` M2 retired; `DEC-004` planned-only. **Do not follow the older “One next action: H04/CMP3 reconciliation” section below as current work** — it is dated 2026-10-29 history. Read [CURRENT_STATE.json](CURRENT_STATE.json) (`selected_view: 2026-12-13-ai-context-hygiene`) and [ACTIVE_RESEARCH_HANDOFF.md](ACTIVE_RESEARCH_HANDOFF.md) top banner first.

> **Latest orientation — 2026-12-11 (`v4.0.0` Substrate / Ecosystem Separation on `main`):** `origin/main` is `d9d27885` (`#979` verify-packet and boundary guide, `#980` version locks and notes). `pyproject.toml`, `PUBLIC_API_LOCK.json`, and `SUBSTRATE_CONTRACTS.json` are `4.0.0`. Tag `v4.0.0` is `d9d27885`, and PyPI serves `t81==4.0.0`. Read [`SUBSTRATE_ECOSYSTEM_BOUNDARY.md`](../architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md), [`OVERVIEW.md`](../architecture/OVERVIEW.md), [`docs/releases/v4.0.0.md`](../releases/v4.0.0.md), and [CURRENT_STATE.json](CURRENT_STATE.json) (`selected_view: 2026-12-11-v400-tagged`). Frozen ISA remains `TISC v1.9.0`; active holds (`F01 M1–M6 STOP`, `SCG-08` Option B unauthorized, `H01`/10A `BLOCKED`, `T81-AIOPT-001` M2 `EXECUTION_BLOCKED`, `DEC-004` Horizon D planned-only) remain intact.

> **Latest orientation — 2026-12-02 (Unified `v2.3.1` Release Train & `SCG-08` Option A Closure):** `origin/main` reached `57fbb04c5` (`#925`, `#931`, `#935`, `#934`, `#933`), and the `v2.3.1` release train integrates `#927` + `#937` (MCP airlock `.apl` path rules, `trit = 0` quarantine approve/reject + TLA+ TLC, `t81 receipt inspect` + `t81.inspector`), `#926`, `#936` (quarterly AI KMS rotation `2026q2`/`2026q3`), `#923`, `#915`, `#938` (`RFC-00E1` ratified; `SCG-08` Option A closed: Tier 1 `H02-A` `SUPPORTED` over $10^7$ carry steps, Tier 2 `H02` software limb work `FALSIFIED` across `64–1024` bits; Option B unauthorized), and `#922` ([`docs/releases/v2.3.1.md`](../releases/v2.3.1.md)). `PUBLIC_API_LOCK.json` and `pyproject.toml` are at `2.3.1` (`git diff include/` empty). See [CURRENT_STATE.json](CURRENT_STATE.json) (`selected_view: 2026-12-02-v231-release-train`). Frozen ISA remains `TISC v1.9.0`; active holds (`F01 M1–M6 STOP`, `SCG-08 Option B unauthorized`, `H01`/10A `BLOCKED`, `AXION-AI-001 HD01–HD06`, `T81-AIOPT-001 M2 EXECUTION_BLOCKED`) remain intact.

> **Earlier orientation — 2026-11-30 (`a4df968a`):** Observed at `a4df968a` on 2026-11-30, after `#913` (`#914` and `#912` were already on `main`). `PUBLIC_API_LOCK.json` and `pyproject.toml` were `2.3.1`, the `v2.3.1` tag was unpushed so PyPI still served `t81==2.3.0`, and open pull requests at that observation were drafts `#789`–`#791`, `#915`, `#917`, and `#919`. Earlier orientations named `main` `8c49c6b8` (`v2.3.0`) and `8aa086906` (`v2.2.0`). Frozen ISA remained `TISC v1.9.0`, and holds `F01 M1–M6 STOP`, `SCG-08 Gate 2 NO-GO`, `H01`/10A `BLOCKED`, `AXION-AI-001 HD01–HD06`, and `T81-AIOPT-001 M2 EXECUTION_BLOCKED` stayed in force. See [ACTIVE_RESEARCH_HANDOFF.md](ACTIVE_RESEARCH_HANDOFF.md) and [START_HERE.md](START_HERE.md).

> **Latest orientation — 2026-11-26:** `main` was then at `8aa086906` with 100% green post-merge CI and `0` open Dependabot PRs after merging Waves 0–4 (`#873`–`#880`), `Inference Benchmark` PR-based push fix (`#881`), Phase 3 `H06-MEM-04` `R3`/`R4` boundary tightening & sparse-aware dispatch (`#882`), and Dependabot batch (`#866`, `#868`, `#870`, `#883`). See [CURRENT_STATE.json](CURRENT_STATE.json) (`selected_view: 2026-11-26-waves-0-4-phase3-merged`), [START_HERE.md](START_HERE.md), and [ACTIVE_RESEARCH_HANDOFF.md](ACTIVE_RESEARCH_HANDOFF.md). Next queued lanes (not started on that date): M2 (persistent MCP receipt ledger) and M3 (Python SDK governed execution). All frozen contracts (`TISC v1.9.0`, `PUBLIC_API_LOCK.json` `v2.2.0`), held PR `#859`, and active research holds (`F01 M1–M6 STOP`, `SCG-08 Gate 2 NO-GO`, `H01`/10A `BLOCKED`, `AXION-AI-001 HD01–HD06`) remain intact.

> **Latest orientation — 2026-11-08:** Begin with [T81_COMPLETE_STATUS_2026-11-08.md](history/T81_COMPLETE_STATUS_2026-11-08.md) for the current SCG-03/04/05/06 and Issue #717 state. Main `e45c5435aa47d4ccb8f343798214eb917352c871`; #732 and #733 were open. F6 is an unsafe `noexcept` failure-mode change; F2/F3 end-to-end oracle claims and nine-check CI attribution need revision. Codex review on #733 did not complete. The 2026-11-05 CPA/ISA gate below is historical and must not override newer maintainer decisions. No new implementation, merge, or benchmark authorization is implied.

> **Base-81 legacy-claims correction (2026-11-06):** Earlier assistant-generated context claimed 4.32 bits per Base-81 digit and inferred compression, SIMD, AI acceleration and computational superiority from fewer digits. **Do not load those claims as research facts.** See [dated correction / tombstone](history/BASE81_LEGACY_CLAIMS_CORRECTION_2026-11-06.md). Correct capacity is `log2(81) ≈ 6.33985` bits per four-trit digit; any advantage requires measured matched baselines. The source PDF attribution of the legacy explanation is unverified.

> **Current research gate — 2026-11-05 (supersedes older operational next steps below).** Read [START_HERE.md](START_HERE.md#13-current-research-gate--2026-11-05-after-cpa-006-and-isa-001) and the latest addendum of [ACTIVE_RESEARCH_HANDOFF.md](ACTIVE_RESEARCH_HANDOFF.md) before acting. CPA-006 reports bounded cross-profile correctness (19/19 frozen-oracle cases; 57 hosted and 57 fresh AArch64 QEMU executions; 1,190 state records). This is not full ISA conformance, physical ternary superiority, or independent-person replication. ISA-001 is a read-only semantic reconciliation **ready for maintainer decision**, not an accepted normative change. PR #710 merged into the experimental integration branch, **not main**. The next task is **T81-ISA-002**, a documentation-only, versioned TISC state-transition RFC and decision matrix. Preserve historical CPA binaries and source receipts; do not implement, benchmark, merge, or reinterpret 13-byte instruction records without separate approval. The machine-readable [CURRENT_STATE.json](CURRENT_STATE.json) deliberately retains its dated 2026-11-02 selected operational inventory until a fully evidenced replacement view is collected; do not treat that inventory as current.

# T81 AI Bootstrap — Fast Research Orientation

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 AI Bootstrap — Fast Research Orientation](#t81-ai-bootstrap-—-fast-research-orientation)
  - [Mission, in 90 seconds](#mission-in-90-seconds)
  - [Evidence boundaries worth carrying forward](#evidence-boundaries-worth-carrying-forward)
  - [H04-R03 dated correctness snapshot — not measurement authorization](#h04-r03-dated-correctness-snapshot-—-not-measurement-authorization)
  - [CMP3 current decision boundary — dated observation, not live authority](#cmp3-current-decision-boundary-—-dated-observation-not-live-authority)
  - [One next action](#one-next-action)
  - [Full context, on demand](#full-context-on-demand)
  - [2026-10-31 fast current-state overlay](#2026-10-31-fast-current-state-overlay)
  - [2026-10-31 incremental handoff note — ADM-2](#2026-10-31-incremental-handoff-note-—-adm-2)
  - [2026-11-01 urgent AIOPT M2 orientation](#2026-11-01-urgent-aiopt-m2-orientation)

<!-- T81-TOC:END -->


**Purpose:** Low-context entry point for new ChatGPT, Codex, Jules, and other research sessions.  
**Snapshot:** 2026-10-29; `main` observed at `5fcc717e92311c4b383b2510223f466baf5a11d3` after PR #638 merged. **Refresh all branch, PR, CI, and authorization state before action.**  
**Authority:** Non-normative navigation only. This file neither replaces the six-document [continuity package](START_HERE.md) nor grants experimental, governance, security, merge, or publication authority.

## Mission, in 90 seconds

T81 Foundation is an **experimental computing research platform**, not a validated ternary CPU or commercial operating system. Its central question is whether balanced ternary, Base-81 grouping, or adaptive representations can beat **matched optimized binary baselines** under explicitly stated workloads, total costs, reliability constraints, and physical substrates. The program has three tracks:

- **R — Representation science:** H01–H06; radix economics, arithmetic, grouping, adaptation, circuits, inference.
- **F — Governed execution:** H07; bounded determinism, Axion policy, CanonFS identity, detached evidence. A working governance layer does **not** prove ternary advantage.
- **M — AI research methodology:** H08; provenance, independent checks, claim errors, handoffs.

Preserve the canonical H01–H08 identities from [the JSON register](../research/continuity/HYPOTHESIS_REGISTER_v1.json) and [charter](../research/continuity/MASTER_CONTINUITY_CHARTER_v1.0.md). Distinguish **accepted contracts**, **source-observed behavior**, **reproducible evidence**, **unverified reports**, and **draft proposals**. Consult [START_HERE](START_HERE.md) for the Tier A–E definitions and exact authority precedence.

> **H04-R03-FC1 corrective gate (2026-11-06; reconciled 2026-11-07):** [Dated acceptance-findings addendum](history/H04_R03_ACCEPTANCE_FINDINGS_2026-11-06.md) and [FC1 evidence receipt](../research/continuity/H04_R03_FC1_EVIDENCE_RECEIPT.md) record the corrective implementation merged at `50087972e078a09d7aff79cf6d8ae15db45c17ba` (PR #724) for the three Codex review findings on PR #679. Milestone disposition is **FC1 PARTIAL**: Finding 1 (defensive CI validation hardening) and Finding 2 (admission boundary `ValidatedFrame` and `admitted_random_access`) are FIXED; Finding 3 is REPORTING CORRECTED with functional wire-frame retention enforcement remaining OPEN. Phase C performance measurement remains strictly FROZEN / unauthorized. This is a non-normative review-status overlay, not a replacement for `CURRENT_STATE.json` or the frozen protocol.

## Evidence boundaries worth carrying forward

1. **Hanoi arithmetic:** The isolated historical CWEB routines failed 422/547 positional addition cases and 140/201 multiplication cases; this does not falsify balanced ternary mathematics generally. [Evidence index](EVIDENCE_AND_FINDINGS.md).
2. **Software execution and compactness:** A scoped CPU radix benchmark found packed tryte addition 10.6× slower than its binary ALU comparator; a historical cache-resident packed 2-bit ternary matrix-vector (MatVec) AVX2 benchmark measured **12.91 GFLOP/s** versus **17.15 GFLOP/s** for native INT8 AVX2 (ternary 75.3% of binary throughput; binary approximately 32.8% faster in that workload); a particular TISC artifact was 1,240 bytes versus 157 bytes for conforming Wasm. These results do **not** establish universal performance outcomes for every future workload or substrate. [Evidence index](EVIDENCE_AND_FINDINGS.md).
3. **H01 physical substrate:** The corrected 10A assessment remains **PHYSICAL EVALUATION BLOCKED — MATCHED CHARACTERIZATION DATA UNAVAILABLE**. No measured native three-state silicon advantage follows from 2-bit-encoded RTL. [10A assessment](../research/INVESTIGATION_10A_PHYSICAL_STORAGE_EVIDENCE_ASSESSMENT.md).
4. **H04-R02:** A completed [four-arm packet](../../research/experiments/h04_r02_adaptive_representation/HANDOFF.md) and [results](../../research/experiments/h04_r02_adaptive_representation/RESULTS.md) report a conditional negative outcome when trits incur two-bit binary encoding costs. Its reported DP oracle, cost units, capacity tiers, and counterexamples require independent inspection; the packet was **not rerun** for this bootstrap. Do not rebuild this experiment as though it were missing.
5. **H07 Baseline-X:** The [local precursor](../../examples/governance/accountable-computation/REPORT.md) did **not** deploy the complete Wasmtime/OPA comparator. Its A/B/C negative-case results were 0/150, **90/150**, and 0/150 unauthorized result creations respectively; preserve the B-arm failure. Custom-VM necessity and comparator equivalence for this precursor remain a separate question from later `H07` closure. Accepted [RFC-00D4](../../spec/rfcs/RFC-00D4-accountable-decision-bundle.md) is the spec record; this precursor report is an earlier experiment, and the draft companion profile is [`docs/reference/rfcs/RFC-00D4-agent-receipt-handoff.md`](../reference/rfcs/RFC-00D4-agent-receipt-handoff.md).

## H04-R03 dated correctness snapshot — not measurement authorization

**As of 2026-11-02**, Candidate A implementation and correctness validation were reported; PRs [#679](https://github.com/t81dev/t81-foundation/pull/679) and [#680](https://github.com/t81dev/t81-foundation/pull/680) were open, and **Phase C performance measurement was not authorized**. At a subsequent repository check on **2026-11-06**, both PRs were merged; this change in PR state does **not** itself prove Phase C authorization or performance results. Refresh the authorization record before acting. [Candidate A review](../research/continuity/H04_R03_CANDIDATE_A_ACCEPTANCE_REVIEW.md).

## CMP3 current decision boundary — dated observation, not live authority

- [PRs #632–#637](https://github.com/t81dev/t81-foundation/pulls) were **open/unmerged** when checked on 2026-10-29. #634 and #635 contain overlapping protocol revisions; #636 is an unexecuted prototype. Never infer acceptance from an AI-authored PR title or body.
- [PR #637](https://github.com/t81dev/t81-foundation/pull/637) head was `42b9f6240b136b19c52476727f9f78d2c2c01c08`. Its [authority record](https://github.com/t81dev/t81-foundation/blob/42b9f6240b136b19c52476727f9f78d2c2c01c08/experiments/cmp3_decision_advantage/protocol/AUTHORITY.md) and [activation record](https://github.com/t81dev/t81-foundation/blob/42b9f6240b136b19c52476727f9f78d2c2c01c08/experiments/cmp3_decision_advantage/protocol/ACTIVATION.json) **report explicit maintainer approval of prospective M1–M4/r1 and non-performance publication/validation**. This is a source-recorded instruction, not an independently authenticated production signature.
- The original [PR #635 protocol](https://github.com/t81dev/t81-foundation/pull/635) has Git blob `0fbe0b4da1614867bf51b1c3eaf200f82d789a65`; [#637 preserves its exact bytes separately](https://github.com/t81dev/t81-foundation/blob/42b9f6240b136b19c52476727f9f78d2c2c01c08/experiments/cmp3_decision_advantage/protocol/ORIGINAL_PR635_PROTOCOL.md). Do not confuse this frozen original with the working `docs/research/TERNARY_ADVANTAGE_CANDIDATES.md` on #637.
- The [r1 validation report](https://github.com/t81dev/t81-foundation/blob/42b9f6240b136b19c52476727f9f78d2c2c01c08/experiments/cmp3_decision_advantage/evidence-r1-publication/VALIDATION.md) reports passing macOS Clang and Python tests, but **GNU/Linux, PMU, production T1–T8 runner/attestation, and signed eligibility remain incomplete**. **MEASUREMENT BLOCKED — PMU_UNAVAILABLE; measurement NOT AUTHORIZED.** No experimental performance result was collected.

## One next action

> **Superseded as live guidance (2026-12-13):** The H04/CMP3 reconciliation text below is retained as dated 2026-10-29 history. It is **not** the current next action. Current next gate: keep `v4.0.0` holds/freezes intact while finishing the post-tag substrate spin on this branch (airlock/consumer path, model-import sealing, GHCR `cli/docker` path), then choose a maintainer-authorized scientific falsifier only with a fresh preregistration. See `CURRENT_STATE.json` view `2026-12-13-ai-context-hygiene`.

**Read-only H04/CMP3 reconciliation.** *(Historical 2026-10-29 instruction — do not treat as current.)* Pin fresh `main` and PR heads. For H04-R02, inspect the existing oracle and raw results without treating the conditional model verdict as universal. For CMP3, compare #634/#635 original protocol identities and #637 r1 approved-amendment chain against the current harness, independent oracle, statistical thresholds, binary-control equivalence, PMU availability, T1–T8 trust claims, and the corrected 10A limits.

**Deliverable:** A source/commit-pinned discrepancy table with columns *claim, exact source, inspected or reproduced, contradiction/gap, decision needed*. End with one human gate: approve a bounded review task, remain blocked, or select a distinct falsifier.

**Stop:** Missing source identity, unresolved protocol ancestry, invalid or non-equivalent controls, missing trustworthy artifacts or required PMU, incomplete signed runner/eligibility, or absent human authorization. Do not run performance experiments, merge PRs, change protections, accept RFCs, or activate production policy merely because this bootstrap exists.

## Full context, on demand

This short file supports orientation and task routing. **Before conducting a research or implementation task, follow the six-file order prescribed by [START_HERE](START_HERE.md)**:

1. [START_HERE](START_HERE.md)
2. [RESEARCH_IDENTITY](RESEARCH_IDENTITY.md)
3. [SYSTEM_ARCHITECTURE](SYSTEM_ARCHITECTURE.md)
4. [EVIDENCE_AND_FINDINGS](EVIDENCE_AND_FINDINGS.md)
5. [DECISIONS_AND_GOVERNANCE](DECISIONS_AND_GOVERNANCE.md)
6. [ACTIVE_RESEARCH_HANDOFF](ACTIVE_RESEARCH_HANDOFF.md)

Append a dated session entry to the handoff **only when the task authorizes repository edits**. Leave historical negative results and accepted contract identities untouched.

---

## 2026-10-31 fast current-state overlay

**Checked `main`:** `f775680aba7db200691c0f4e2a3174b0e7e51581`. This update overrides the *operational next-action* advice in the older dated CMP3 section above, without erasing its historical content.

- **Archaeology:** [#651](https://github.com/t81dev/t81-foundation/pull/651) remains open and unmerged at `caf9b3fcf1d39d65d51af5311c729f705581f56f`. [#653](https://github.com/t81dev/t81-foundation/pull/653) is open/unmerged at `2229abf23b5f8618eca7a532e71966b32e79eb98`; it is intended to correct #651, not a separately accepted inventory. Direct file inspection at that #653 head still found `CLM-003` claiming no AT advantage under symmetric metadata scaling; **do not accept this as a universal scientific result.** The proposed elimination of path-inferred Tier A must also be independently rechecked in classifier, regenerated inventory, and tests.
- **ADM-2:** [#652](https://github.com/t81dev/t81-foundation/pull/652) remains open/unmerged at `e2e5a25b17ab37198e5fe2d53b68792963fd088f`. Codex reported **local-only** candidates A `0c22ac323484e37cc85f95201bd4dc01729dedb4` (baseline maintenance) and B `826887b40c62de9c6c903f319bbfbe905baa9911` (header isolation, stacked on A). These commits/branches were not published; do not treat them as remotely verified or integrated. Codex's attached `ADM2_BASELINE_RECOVERY.md` reports focused macOS ARM64 CTests, C++20/23 engine translation-unit compilation, TSan and ASan/UBSan queue checks, and bounded `SnapshotRef` source compatibility. It also reports worker lifecycle/request-delivery failures, unresolved Linux/Windows checks, and inherited API-lock/architecture failures. No inference execution readiness, broad ABI certification, or green integration gate is claimed.
- **Governance/API:** [#649](https://github.com/t81dev/t81-foundation/pull/649) and [#650](https://github.com/t81dev/t81-foundation/pull/650) remain draft/unmerged; proposed SDK compatibility transition RFC-00E9 and API-lock changes are not accepted by these documents.
- **Research correction:** Investigation 10A stays **PHYSICAL EVALUATION BLOCKED — MATCHED CHARACTERIZATION DATA UNAVAILABLE**. H04-R02 retains a conditional model result `AT=1210 < AB=1250` at `r=1.60` for `boundary_oscillation` under the specified 10-bit Tier-0 control, with unequal 6-trit versus 10-bit native capacity and Classification D methodological limitations. This is **not native hardware proof**.

**Next bounded decision:** Independently reconcile #653's actual changed files and source-based claim tiers; independently review local ADM-2 A/B candidate reports and platform/governance blockers before authorizing publication. Keep the two workstreams separate. No merge, performance measurement, RFC acceptance, or protection change is implied.

---

## 2026-10-31 incremental handoff note — ADM-2

A subsequent operator report describes two **local, unpushed and unmerged** candidates: baseline maintenance `repair/adm2-baseline` at `0c22ac323484e37cc85f95201bd4dc01729dedb4`, based on `f775680aba7db200691c0f4e2a3174b0e7e51581`, and ADM-2 M1 `repair/adm2-m1` at `826887b40c62de9c6c903f319bbfbe905baa9911` (two commits after A). Reported macOS ARM64 validation: A, two selected CTests; B, five selected CTests; engine translation unit compilation. These are **operator-reported local results**, not independently inspected repository artifacts or cross-platform qualification. No merge, publication, activation or performance advantage follows. Obtain local patch/commit evidence before integrating this work. Older CMP3 statuses above remain dated snapshots.

---

## 2026-11-01 urgent AIOPT M2 orientation

For current work, read [ACTIVE_RESEARCH_HANDOFF.md](ACTIVE_RESEARCH_HANDOFF.md), then PRs [#671](https://github.com/t81dev/t81-foundation/pull/671), [#672](https://github.com/t81dev/t81-foundation/pull/672), [#673](https://github.com/t81dev/t81-foundation/pull/673), [#674](https://github.com/t81dev/t81-foundation/pull/674). All four were observed open/unmerged on 2026-11-01. M2 is **not authorized**. The original sum/count serialization workload was rejected as insufficiently discriminating; modular polynomial evaluation is a **candidate only**. Do not confuse algorithm routing with representation selection or either with ternary-specific physical advantage. Seven P1 acceptance gates remain open. Next task: maintainer selects a bounded S/A study versus deferring M2 pending a defensible T-specific hypothesis; then independent protocol review before any implementation/benchmark approval. Refresh PR heads and CI; preserve all prior negative evidence.
