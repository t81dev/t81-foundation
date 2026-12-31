# T81 Research Continuity — START_HERE

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 Research Continuity — START_HERE](#t81-research-continuity-—-start_here)
  - [Current State (2026-12-30)](#current-state-2026-12-30)
  - [1. T81 Identity in One Paragraph](#1-t81-identity-in-one-paragraph)
  - [2. Research Mission and Boundaries](#2-research-mission-and-boundaries)
    - [Core Boundaries](#core-boundaries)
  - [3. Document Loading Order](#3-document-loading-order)
  - [4. Authority Depends on the Question](#4-authority-depends-on-the-question)
  - [5. Evidence Classification Rules](#5-evidence-classification-rules)
  - [6. Current-State Verification Requirements](#6-current-state-verification-requirements)
  - [7. Prohibited Assumptions and Overclaims](#7-prohibited-assumptions-and-overclaims)
  - [8. Research Continuation Protocol & Contradiction Resolution](#8-research-continuation-protocol-&-contradiction-resolution)
    - [Continuation Protocol](#continuation-protocol)
    - [Resolving Contradictions](#resolving-contradictions)
  - [9. Rules for Updating the Continuity Package](#9-rules-for-updating-the-continuity-package)
  - [10. Historical Status Overlays](#10-historical-status-overlays)

<!-- T81-TOC:END -->


**Document ID:** `docs/ai-context/START_HERE.md`
**Version:** 1.1.0 · **Last Reviewed:** 2026-12-30
**Source Snapshot:** `origin/main` at `56ec261d6be03faca89269eb1bd36e8c74ea0047` (refresh before use; tag `v4.0.0` remains `d9d27885`)
**Status:** Non-normative navigation and research handoff index; not an accepted contract or independent verification

---

## Current State (2026-12-30)

- **Repository:** `origin/main` is `56ec261d6` after PR [`#997`](https://github.com/t81dev/t81-foundation/pull/997). The release is `v4.0.0` (`d9d27885`), and PyPI serves `t81==4.0.0`. Unmerged branch `fix/eval-correctness` (`bdd7b4541`) carries CLI contract repairs, opt-in `llama.cpp` (`#1002`) / ONNX Runtime (`#1000`) runners (default OFF), local-only `t81 model resolve-hf` (`#999`, `#1003`), and AVX-512 VPOPCNTDQ Dual-Rail (`#1004`).
- **Latest review:** [T81_STATUS_2026-12-30_POST_PR997.md](history/T81_STATUS_2026-12-30_POST_PR997.md). The `selected_view` in [CURRENT_STATE.json](CURRENT_STATE.json) holds the machine-readable state.
- **Frozen surfaces:** `TISC v1.9.0` (209 opcodes), [`PUBLIC_API_LOCK.json`](../governance/PUBLIC_API_LOCK.json) `4.0.0`, and `include/t81/**/*.hpp`.
- **Active holds:** `F01` M1–M6 `STOP`; `SCG-08` Option A closed and Option B unauthorized; `H01`/10A `BLOCKED`; `AXION-AI-001` archived; `T81-AIOPT-001` M2 `EXECUTION_BLOCKED`; the [H05 abstention protocol](../research/proposals/H05_ABSTENTION_COST_PROTOCOL_v0.1.md) is unauthorized; ARCH-003 `HOST_CLOCK_ENFORCEMENT_BLOCKED`.
- **`DEC-004`:** Horizon D neural OS helpers in the [AI OS blueprint](../architecture/AI_OS_STRATIFIED_BLUEPRINT.md) are planned only. Any learned helper is an advisory Plane 2 proposer with no direct write authority, a declared `reproducibility_class`, and a deterministic fallback.
- **Next gate:** Observe several clean nightly `T81 Foundation CI` runs on `main`, then close CI-04.

This summary grants no merge, release, hold lift, RFC acceptance, or experiment authority.

---

## 1. T81 Identity in One Paragraph

T81 Foundation is an implemented experimental computing architecture and scientific research platform investigating alternative digital representations (balanced ternary, Base-81 tryte grouping, adaptive radix tiering) and policy-governed deterministic execution. T81 defines TISC (Ternary Instruction Set Computer) as its core computational instruction contract, with bounded cross-profile execution demonstrated across both a hosted virtual machine (T81VM) and a bare-metal freestanding microkernel environment (Axion OS on AArch64 QEMU). The program combines scientific research into mathematical, algorithmic, and physical substrate advantages (Track R) with foundation systems engineering for bit-exact cross-platform determinism, content-addressed artifact identity via CanonFS, pre-side-effect policy authorization via Axion, and detached accountable evidence verification (Track F). T81 is not a commercial desktop operating system or a production CPU product; it is a functioning experimental computational architecture and hypothesis-driven empirical research instrument designed to determine under what exact assumptions, workloads, cost models, and physical substrates non-binary computational representations yield defensible advantages over optimized conventional baselines.

---

## 2. Research Mission and Boundaries

The central scientific question of T81 is:

> **Under what assumptions, workloads, cost models, and physical substrates can ternary or alternative computational representations demonstrate reproducible, practically meaningful advantages over appropriately optimized conventional alternatives?**

### Core Boundaries
- **Exploratory Science vs. Productization:** The researcher's objective is scientific discovery. Do not confuse working software prototypes with validated physical or computational advantages.
- **Track R (Scientific Computing & Alternative Representations):** Focuses on radix theory, balanced ternary arithmetic, 3-state algebra, adaptive tiering, and low-bit weight formats.
- **Track F (Foundation Systems & Governance Engineering):** Studies scoped deterministic execution (DCP), math surfaces covered by accepted [RFC-0030](../../spec/rfcs/RFC-0030-deterministic-math-subsystem.md), CanonFS identity and the accepted v1 [RFC-00D1](../../spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md) interchange, and Axion pre-side-effect policy paths. Draft [RFC-00D2](../../spec/rfcs/RFC-00D2-daios-target-architecture-and-sequencing.md) is a target-architecture map, not an Axion enforcement contract. Track F supports Track R; it does not prove ternary superiority.
- **Track M (AI-Assisted Research Methodology):** Tracks prompt-to-code provenance, AI error rates, and research iteration trustworthiness.

---

## 3. Document Loading Order

Start with this document, then read only the sections your task needs:

| Need | Read |
| :--- | :--- |
| Live status and next gate | The latest review linked above and the last session entry in [`ACTIVE_RESEARCH_HANDOFF.md`](ACTIVE_RESEARCH_HANDOFF.md) |
| Holds, RFCs, and authorization | [`DECISIONS_AND_GOVERNANCE.md`](DECISIONS_AND_GOVERNANCE.md) §2, §4, §5, §11, §12, and the newest dated section |
| Hypotheses H01–H08 | [`RESEARCH_IDENTITY.md`](RESEARCH_IDENTITY.md) §3 |
| Component map | [`SYSTEM_ARCHITECTURE.md`](SYSTEM_ARCHITECTURE.md) §1–§2 and the newest dated section |
| Evidence and negative results | [`EVIDENCE_AND_FINDINGS.md`](EVIDENCE_AND_FINDINGS.md) §1 and §4, plus the newest dated section |
| Maintenance work | [`AGENTS.md`](../../AGENTS.md) and [`BUILDABLE_NEXT_STEPS.md`](../BUILDABLE_NEXT_STEPS.md) |

Dated addenda in these files are history unless they are the newest section. For a full research orientation, read the six documents in this order: `START_HERE.md`, `RESEARCH_IDENTITY.md`, `SYSTEM_ARCHITECTURE.md`, `EVIDENCE_AND_FINDINGS.md`, `DECISIONS_AND_GOVERNANCE.md`, `ACTIVE_RESEARCH_HANDOFF.md`.

---

## 4. Authority Depends on the Question

1. **Scientific identifiers and historical lineage:** The [H01–H08 register](../research/continuity/HYPOTHESIS_REGISTER_v1.json) and [Master Continuity Charter](../research/continuity/MASTER_CONTINUITY_CHARTER_v1.0.md) govern canonical hypothesis identities, source lineage and historical scope.
2. **Normative implementation requirements:** Accepted specifications and explicitly adopted contracts define required behavior for their declared surfaces. Draft RFCs—including [RFC-00D2](../../spec/rfcs/RFC-00D2-daios-target-architecture-and-sequencing.md) and [RFC-00D0](../../spec/rfcs/RFC-00D0-base81-aware-tcp-ip-stack.md)—remain proposals. Implementation code and passing tests cannot override an accepted contract.
3. **Empirical observations:** Pinned source, independent oracle, raw experimental artifacts, executed assertions, corrective reports and actual CI receipts establish what was observed in the exact tested scope. If observed behavior conflicts with a contract, document the discrepancy and seek correction or authorization; never redefine the contract by inference.
4. **Current operational decisions:** Dated maintainer approvals and freshly checked GitHub branch/PR state determine what is currently authorized or integrated. A PR description, AI report, or green check alone does not grant permission.
5. **This continuity package:** A non-normative index to primary records. Its summaries never supersede canonical sources, recorded negative evidence, or acceptance decisions.

**Conflict rule:** Separate normative requirements, actual implementation behavior and scientific evidence. Cite both conflicting sources and stop short of declaring either an unauthorized amendment or a new scientific conclusion.
---

## 5. Evidence Classification Rules

Every claim or finding in T81 research must be explicitly tagged with its evidence tier:

| Tier | Definition | Standard of Proof Required |
| :--- | :--- | :--- |
| **Tier A** | **Reproduced on Pinned Source:** Executed and verified locally with pinned commit SHA and reproducible artifacts. | Runnable test/experiment script passing cleanly under default toolchain. |
| **Tier B** | **Inspected Source Code:** Verified by direct inspection of implementation code, but without executable integration test. | Code path and line references in active repository files. |
| **Tier C** | **Historical / External Report:** Unverified AI synthesis, user report, or historical document. | Document reference; marked explicitly as UNVERIFIED. |
| **Tier D** | **Mathematical / Model Derivation:** Theoretical derivation or software model under explicit stated assumptions. | Formal proof or Python script model with explicit parameter boundaries. |
| **Tier E** | **Proposal / Speculation:** Unimplemented design proposal, hypothesis, or future hardware aspiration. | Explicitly labeled as PROPOSAL or SPECULATION. |

---

## 6. Current-State Verification Requirements

Before taking any operational or research action:
- **Do NOT assume code works because a README describes it.** Inspect the source files and run the corresponding CTest target or verification script.
- **Do NOT assume a PR is merged or CI is green.** Verify git branch heads using `git log` or `git status`.
- **Do NOT re-explain or re-open resolved decisions.** Check [`docs/ai-context/DECISIONS_AND_GOVERNANCE.md`](DECISIONS_AND_GOVERNANCE.md) before proposing architectural shifts.

---

## 7. Prohibited Assumptions and Overclaims

Research agents are strictly forbidden from repeating or generating the following invalid claims:

1. **PROHIBITED:** Claiming software CPU ternary arithmetic or SWAR tryte packing provides an execution speedup on general-purpose binary CPUs (Falsified in the tested workloads: software tryte addition was $10.6\times$ slower than 64-bit binary ALU addition; historical cache-resident packed 2-bit ternary AVX2 matrix-vector multiplication measured **12.91 GFLOP/s** versus **17.15 GFLOP/s** for native INT8 AVX2, or **75.3%** of the binary baseline throughput, consistent with a SIMD decode tax). These are workload-specific negatives, not universal radix claims.
2. **PROHIBITED:** Claiming T81 is a commercial operating system running on physical ternary microprocessors (Falsified: no physical ternary silicon exists in the repository; all execution uses binary hardware emulation).
3. **PROHIBITED:** Claiming that a custom VM is strictly necessary **or** that Wasmtime + OPA has already demonstrated equivalent safety in the complete Baseline-X protocol. The [bounded precursor report](../../examples/governance/accountable-computation/REPORT.md) did not deploy Wasmtime/OPA; the [claim register](../../research/experiments/research_001/CLAIM_REGISTER.md) leaves that comparison under active test. The later [H07 comparison](../research/H07_WASMTIME_OPA_COMPARISON.md) closed H07 as `PARTIALLY SUPPORTED (REGIME-BOUNDED)`, and Protocol 001 remains `NOT READY`.
4. **PROHIBITED:** Redefining, renumbering, or silently closing canonical hypotheses H01–H08.
5. **PROHIBITED:** Treating bounded cross-profile execution correctness (CPA-004/CPA-005) as proof of ternary speed, energy, or hardware performance superiority.
6. **PROHIBITED:** Asking incoming AI agents to re-establish whether bounded cross-profile TISC execution works. The cross-profile agreement between hosted T81VM and freestanding Axion OS across 25 observation boundaries is established evidence.

---

## 8. Research Continuation Protocol & Contradiction Resolution

### Continuation Protocol
1. Load the sections in §3 that match the task.
2. Read the newest entry in [`docs/ai-context/ACTIVE_RESEARCH_HANDOFF.md`](ACTIVE_RESEARCH_HANDOFF.md) to identify the next action.
3. Formulate a falsifiable experiment or bounded implementation task.
4. Run only task-authorized, available verification commands; log exact commands and failures, or mark them NOT RUN.
5. Inspect exact source, test output, artifact identities and live PR status with available read-only tools.
6. Propose a dated handoff entry, and append it only within the authorization scope of the current task. Do not rewrite canonical append-only history.

### Resolving Contradictions
If repository files contain conflicting statements:
1. Do NOT silently choose the convenient version.
2. Report the explicit contradiction, citing exact file paths and commit SHAs.
3. Apply Section 4 to distinguish normative contract, empirical observation and current approval; do not promote observed defects into contract changes.
4. Record the contradiction in [`docs/ai-context/ACTIVE_RESEARCH_HANDOFF.md`](ACTIVE_RESEARCH_HANDOFF.md) under "Unresolved Contradictions."

---

## 9. Rules for Updating the Continuity Package

- The six files in `docs/ai-context/` are a living, non-normative research index.
- `ACTIVE_RESEARCH_HANDOFF.md` is updated at the conclusion of every research session using the append-only session handoff template.
- `START_HERE.md`, `RESEARCH_IDENTITY.md`, `SYSTEM_ARCHITECTURE.md`, `EVIDENCE_AND_FINDINGS.md`, and `DECISIONS_AND_GOVERNANCE.md` are modified only when a new empirical finding, accepted RFC, or governance decision supersedes previous state.
- Never erase historical evidence or negative experimental results when updating documents.
- Keep one live status block at the top of `START_HERE.md`, `BOOTSTRAP.md`, and `ACTIVE_RESEARCH_HANDOFF.md`. Move a superseded block into `history/` when replacing it.


---

## 10. Historical Status Overlays

Preserved for audit traceability. Live guidance is the Current State section at the top of this file.

- 2026-12-29: [T81_STATUS_2026-12-29_POST_PR993.md](history/T81_STATUS_2026-12-29_POST_PR993.md) · [Archived overlays and addenda](history/ARCHIVED_OVERLAYS_2026-12-29.md)

- 2026-12-29: [T81_STATUS_2026-12-29_V400_MAINTENANCE.md](history/T81_STATUS_2026-12-29_V400_MAINTENANCE.md)
- 2026-11-30: [T81_RESEARCH_STATUS_2026-11-30_SELF_HOSTING_SPRINTS_1_3.md](history/T81_RESEARCH_STATUS_2026-11-30_SELF_HOSTING_SPRINTS_1_3.md)
- 2026-11-23: [T81_RESEARCH_STATUS_2026-11-23_V220_POSTMERGE.md](history/T81_RESEARCH_STATUS_2026-11-23_V220_POSTMERGE.md) · [T81_RESEARCH_STATUS_2026-11-23_BY_AI_FOR_AI_COEXISTENCE.md](history/T81_RESEARCH_STATUS_2026-11-23_BY_AI_FOR_AI_COEXISTENCE.md)
- 2026-11-20: [T81_RESEARCH_STATUS_2026-11-20_MONOLITH_SPLIT.md](history/T81_RESEARCH_STATUS_2026-11-20_MONOLITH_SPLIT.md)
- 2026-11-19: [T81_RESEARCH_STATUS_2026-11-19_V210_CONSOLIDATION.md](history/T81_RESEARCH_STATUS_2026-11-19_V210_CONSOLIDATION.md) · [T81_RESEARCH_STATUS_2026-11-19_V201_DUALRAIL_FULLSTACK.md](history/T81_RESEARCH_STATUS_2026-11-19_V201_DUALRAIL_FULLSTACK.md)
- 2026-11-18: [T81_RESEARCH_STATUS_2026-11-18_V2_MCP_AIRLOCK.md](history/T81_RESEARCH_STATUS_2026-11-18_V2_MCP_AIRLOCK.md) · [V2_0_0_AUDIT_AND_HORIZON_2026-11-18.md](history/V2_0_0_AUDIT_AND_HORIZON_2026-11-18.md)
- 2026-11-17: [T81_RESEARCH_STATUS_2026-11-17_PR824.md](history/T81_RESEARCH_STATUS_2026-11-17_PR824.md) · [T81_PM_STATUS_2026-11-17.md](history/T81_PM_STATUS_2026-11-17.md)
- 2026-11-15: [T81_RESEARCH_STATUS_2026-11-15.md](history/T81_RESEARCH_STATUS_2026-11-15.md) · [Architecture Assessment](../../archive/records/audits/2026-11-15-architecture-assessment/README.md)
- 2026-11-13: [T81_RESEARCH_STATUS_2026-11-13.md](history/T81_RESEARCH_STATUS_2026-11-13.md)
- 2026-11-12: [T81_RESEARCH_STATUS_2026-11-12.md](history/T81_RESEARCH_STATUS_2026-11-12.md)
- 2026-11-10: [T81_RESEARCH_STATUS_2026-11-10.md](history/T81_RESEARCH_STATUS_2026-11-10.md)
- 2026-11-09: [T81_RESEARCH_STATUS_2026-11-09.md](history/T81_RESEARCH_STATUS_2026-11-09.md)
- 2026-11-08: [T81_COMPLETE_STATUS_2026-11-08.md](history/T81_COMPLETE_STATUS_2026-11-08.md)
- 2026-11-03: [BASE01_2026-11-03.md](history/BASE01_2026-11-03.md)
- 2026-11-02: [PR/source receipt](receipts/2026-11-02-pr678-observations.json)
