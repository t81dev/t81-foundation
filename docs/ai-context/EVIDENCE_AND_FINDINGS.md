> **2026-12-30 evidence overlay:** No new scientific experiment was run. Local Tier A engineering checks on `fix/eval-correctness@bdd7b4541` are recorded in the 2026-12-30 section at the end of this file, including a CTest registration defect caught in `t81_cli_model_resolve_hf_test`.

> **2026-12-29 evidence overlay:** No new scientific experiment was run. The experimental substrate conformance kit and the repository refresh merged through PR `#993` are engineering correctness evidence, summarized in the 2026-12-29 section at the end of this file.

> **2026-12-13 evidence hygiene overlay:** Lead dispositions below now include closed **`H07`** (`PARTIALLY SUPPORTED (REGIME-BOUNDED)`, `#906`) and closed **`SCG-08` Option A** (`H02-A` Supported / software limbs Falsified, `#938`). Older precursor and Gate-2-NO-GO wording later in this file remains dated history. No experiments were rerun by this documentation update.

> **2026-11-08 evidence overlay:** See [T81_COMPLETE_STATUS_2026-11-08.md](history/T81_COMPLETE_STATUS_2026-11-08.md) for SCG-06 F1–F7 reproduction boundaries and direct CI job-log attribution. F4 is a bounded repair; F6 changes from silent fraction corruption to `noexcept` termination; F2/F3 scripts do not yet prove exact-product mismatch counts. Historical performance/negative evidence below remains valid only within its original tested scope. No tests were independently rerun by this context update.

# T81 Research Continuity — EVIDENCE_AND_FINDINGS

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 Research Continuity — EVIDENCE_AND_FINDINGS](#t81-research-continuity-—-evidence_and_findings)
  - [1. Executive Scientific Evidence Index](#1-executive-scientific-evidence-index)
    - [Summary Disposition Table](#summary-disposition-table)
  - [2. Detailed Empirical Investigation Findings](#2-detailed-empirical-investigation-findings)
    - [2.1 Hanoi Historical Arithmetic Probes (H02)](#21-hanoi-historical-arithmetic-probes-h02)
    - [2.2 TISC ISA Code Compactness Investigation 09-E1 (H03)](#22-tisc-isa-code-compactness-investigation-09-e1-h03)
    - [2.3 Packed Ternary MatVec Performance (`experiments/packed_ternary_matvec/`) (H03, H06)](#23-packed-ternary-matvec-performance-`experimentspacked_ternary_matvec`-h03-h06)
    - [2.4 Software Radix Addition Benchmark (`experiments/radix_comparison/`) (H01, H02)](#24-software-radix-addition-benchmark-`experimentsradix_comparison`-h01-h02)
    - [2.5 Hardware Feasibility & Storage Evidence Assessment (Inv 07 & Inv 10A) (H01, H05)](#25-hardware-feasibility-&-storage-evidence-assessment-inv-07-&-inv-10a-h01-h05)
    - [2.6 Accountable Computation Precursor & Baseline-X (H07)](#26-accountable-computation-precursor-&-baseline-x-h07)
    - [2.7 Adaptive Representation Tiering (H04 & H04-R01)](#27-adaptive-representation-tiering-h04-&-h04-r01)
    - [2.8 AI-Assisted Research Methodology (H08)](#28-ai-assisted-research-methodology-h08)
  - [3. Reproduction Commands](#3-reproduction-commands)
- [1. Build release binaries with test flags enabled](#1-build-release-binaries-with-test-flags-enabled)
- [2. Run radix addition performance benchmark (H01, H02)](#2-run-radix-addition-performance-benchmark-h01-h02)
- [3. Run 2-bit packed ternary MatVec benchmark (H03, H06)](#3-run-2-bit-packed-ternary-matvec-benchmark-h03-h06)
- [4. Run exact float conversion audit oracle](#4-run-exact-float-conversion-audit-oracle)
- [5. Execute full research regression suite](#5-execute-full-research-regression-suite)
  - [4. Unsupported Claims That Must Never Be Repeated](#4-unsupported-claims-that-must-never-be-repeated)
  - [5. Key Discriminating Experiments](#5-key-discriminating-experiments)
  - [6. Evidence interpretation correction — 2026-10-31](#6-evidence-interpretation-correction-—-2026-10-31)
  - [2026-10-31 evidence addendum — local candidate status](#2026-10-31-evidence-addendum-—-local-candidate-status)
  - [2026-10-31 synthesis update: accepted correctness versus unresolved advantage](#2026-10-31-synthesis-update-accepted-correctness-versus-unresolved-advantage)
    - [H04-R03 Phase B (commit-scoped acceptance)](#h04-r03-phase-b-commit-scoped-acceptance)
    - [Comprehensive assessment boundary](#comprehensive-assessment-boundary)
    - [PR #660 baseline-assessment evidence warning](#pr-#660-baseline-assessment-evidence-warning)
  - [2026-11-01 AIOPT-001 M1/M2 evidence boundary](#2026-11-01-aiopt-001-m1m2-evidence-boundary)
  - [2026-11-05 CPA-001 through CPA-005 Cross-Profile Architecture Evidence](#2026-11-05-cpa-001-through-cpa-005-cross-profile-architecture-evidence)
    - [1. Program and Oracle Artifacts](#1-program-and-oracle-artifacts)
    - [2. Dual-Profile Execution Results](#2-dual-profile-execution-results)
    - [3. Evidentiary Distinctions](#3-evidentiary-distinctions)
  - [2026-11-05 CPA-006 bounded conformance and ISA-001 evidence boundary](#2026-11-05-cpa-006-bounded-conformance-and-isa-001-evidence-boundary)
  - [2026-11-30 Hold Reevaluation, `H07` Closure & Self-Hosting Sprints 1–3 Evidence Boundary](#2026-11-30-hold-reevaluation-`h07`-closure-&-self-hosting-sprints-1–3-evidence-boundary)
  - [2026-12-29 substrate kit and repository refresh evidence boundary](#2026-12-29-substrate-kit-and-repository-refresh-evidence-boundary)
  - [2026-12-30 Evaluation & Sync Verification (`fix/eval-correctness@bdd7b4541`)](#2026-12-30-evaluation-&-sync-verification-`fixeval-correctness@bdd7b4541`)

<!-- T81-TOC:END -->


**Document ID:** `docs/ai-context/EVIDENCE_AND_FINDINGS.md`
**Version:** 1.0.4 · **Last Reviewed:** 2026-12-30
**Source Snapshot:** `origin/main` at `56ec261d6` (PR `#997`; tag `v4.0.0` remains `d9d27885`; unmerged branch `fix/eval-correctness` at `bdd7b4541`) (refresh before use)
**Status:** Non-normative index to source-reported findings; no experiments independently rerun in this correction

---

## 1. Executive Scientific Evidence Index

This document indexes source-reported benchmark results, mathematical models, negative findings, and historical reports. Evidence tiers below refer to their **originating packets**, not independent reproduction during this documentation correction. For each claim consult its exact oracle, raw artifacts, correction and tested scope.

### Summary Disposition Table
| Finding / Investigation | Target Domain | Evidence Tier | Primary Outcome | Scientific Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **Hanoi Arithmetic Probes (H02)** | Positional Integer Math | **Tier A** | Addition failed 422/547 cases; multiplication failed 140/201 cases; negation passed 27/27 cases. | **REJECTED** for positional integer claims (CWEB routines use componentwise multiplication). |
| **TISC Code Compactness Inv 09-E1 (H03)** | ISA Density | **Tier A** | TISC binary: 1,240 bytes vs conforming WebAssembly: 157 bytes (size ratio $7.898$). | **NOT SUPPORTED** for compactness claim versus WASM. |
| **Packed Ternary MatVec (H03, H06)** | CPU SIMD Inference | **Tier A** | $75\%$ DRAM memory footprint reduction; VPSHUFB SIMD decode tax limits CPU speed to $75.3\%$ of INT8 AVX2 in cache ($12.91$ vs $17.15\text{ GFLOP/s}$). | **FALSIFIED for CPU MatVec speed**; retained for storage compression. |
| **Radix Addition Comparison (H01, H02)** | ALU Execution Speed | **Tier A** | Software tryte addition ($11.7\text{ ns}$) is $10.6\times$ slower than native 64-bit binary ALU addition ($1.1\text{ ns}$). | **FALSIFIED & FROZEN** for software CPU ternary arithmetic speedup. |
| **Adaptive Tiering H04-R01 (H04)** | Radix × Adaptation | **Tier D** | Theoretical $2\times2$ trace model. Counterexample ($M=256$, $C_3/C_2=1.5$) yields higher ternary cost (9 vs 8). | **CONDITIONAL MODEL SUPPORT ONLY**; physical hardware benefit open. |
| **Adaptive Tiering H04-R02 (H04)** | Four-arm capacity/transition model | **Tier B/C here** | An existing [RESULTS](../../research/experiments/h04_r02_adaptive_representation/RESULTS.md) and [HANDOFF](../../research/experiments/h04_r02_adaptive_representation/HANDOFF.md) report completed FB/AB/FT/AT traces across eight workloads; modeled advantage disappears at the binary two-bit-per-trit cost ratio. | **COMPLETED PACKET, NOT INDEPENDENTLY RERUN HERE**; conditional cost-model result, not universal H04 or silicon closure. |
| **Ternary Hardware Feasibility Inv 07 (H01, H05)** | RTL Synthesis / Area | **Tier B** | Verilog RTL (`rtl/core/t81_top.sv`) synthesizes using two 2-bit binary signals per trit. | **BOUNDED / NOT SUPPORTED** for native 3-state silicon advantage. |
| **Physical Storage Evidence Inv 10A (H01)** | Semiconductor Memory | **Tier C** | No matched 3-state semiconductor cell area, energy, or noise-margin data available. | **PHYSICAL EVALUATION BLOCKED** — missing matched device characterization data. |
| **Integrated System Advantage Inv 08 (H07)** | System Architecture | **Tier A** | Corrective audit established: Computational (NOT SUPPORTED), Assurance (SUPPORTED), Compositional (INCONCLUSIVE), Ternary-Specific (NOT SUPPORTED). | **BOUNDED ASSURANCE SUPPORTED**. |
| **H07 Wasmtime+OPA comparison (`#906`)** | Governed execution vs conventional stack | **Tier A** | T81 `v2.3.0` vs Wasmtime `51.0.0` + OPA `1.23.0` + OpenSSL `3.6.2` on Apple M2 arm64; both `3/3` fail-closed. T81 footprint/RSS/p99 wins; Wasmtime+OPA compute/cold-start wins. | **`PARTIALLY SUPPORTED (REGIME-BOUNDED)`**; not ternary ALU superiority. |
| **SCG-08 Gate 2 Option A (`#938`)** | Multi-precision carry / limb work | **Tier A** | `10^7` contiguous carry steps: `H02-A` Markov occupancy Supported; Tier 2 software limb `W_ops` Falsified (`>2.0×` stop). | **Option A CLOSED**; Option B unauthorized. |
| **Accountable Computation precursor (H07)** | Governance / evidence protocol | **Tier B/C here** | Local A/B/C arms reported 0/150, 90/150 and 0/150 unauthorized result creations respectively in the negative-case set; the full Wasmtime/OPA protocol was **not run** in this precursor. | **Historical precursor**; superseded for the H07 regime claim by `#906`, Protocol 001 still NOT READY. |
| **AI Research Methodology (H08)** | Prompt-to-code provenance | **Tier C / E** | Session histories and provenance records exist; no controlled matched productivity study is cited. | **PROCESS DOCUMENTED; comparative benefit UNTESTED**. |
| **Cross-Profile Architecture CPA-004/005 (H07, Track F)** | Dual-Profile Bounded TISC Execution | **Tier A (committed) / Local (005)** | 351-byte canonical program (SHA-256 `b0649777...`) matches independent math oracle across all 25 boundaries in 3 hosted and 3 bare-metal QEMU boots post-`ExitBootServices`. | **PROVEN BOUNDED ARCHITECTURE**; does not establish ternary performance superiority over binary. |

---

## 2. Detailed Empirical Investigation Findings

### 2.1 Hanoi Historical Arithmetic Probes (H02)
- **Source Pin:** Repository `Hanoi`, commit `59205d76db4aca3da7c0bdc521924b8f9bc52cc3`, file `src/ternary_arithmetic_optimization.cweb`.
- **Methodology:** Isolated extraction and C11 compilation of verbatim CWEB arithmetic routines against an exact balanced integer oracle ($a + 3b + 9c$) across representable non-overflow ranges $[-13, 13]$.
- **Measured Results:**
  - **Addition:** 422 failures among 547 cases. Root cause: normalizes into unbalanced $0/1/2$ digits rather than balanced $-1/0/1$.
  - **Multiplication:** 140 failures among 201 cases. Root cause: componentwise multiplication without positional cross-products (e.g., $(0,1,0) \times (1,0,0)$ returns zero instead of 3).
  - **Negation:** 0 failures among 27 cases ($100\%$ pass rate).
- **Scientific Impact:** Rejects these historical CWEB routines as evidence for positional integer math. Does not invalidate abstract balanced ternary algebra or correct positional adders.

### 2.2 TISC ISA Code Compactness Investigation 09-E1 (H03)
- **Source Pin:** `spec/tisc-spec.md` at commit `bf6dd85834a010044f59766a6aca8c40ac2ba0b9`.
- **Workload:** Standardized benchmark function compiled to TISC bytecode vs WebAssembly MVP bytecode.
- **Measured Results:**
  - Complete TISC artifact: 1,240 bytes.
  - Smallest conforming WebAssembly artifact: 157 bytes.
  - Size ratio: $1,240 / 157 \approx 7.898\times$ larger.
- **Scientific Impact:** Formally **NOT SUPPORTED**. Unpadded WebAssembly variable-length LEB128 encoding is significantly more compact than fixed 81-opcode TISC byte layouts.

### 2.3 Packed Ternary MatVec Performance (`experiments/packed_ternary_matvec/`) (H03, H06)
- **Source Pin:** Commit `f6d4d680709c5c6c98b305628e04346f5ef61620`, file `experiments/packed_ternary_matvec/benchmark.cpp`.
- **Setup:** 2-bit packed ternary weight matrix ($[-1, 0, +1]$ packed 4 trits per byte) multiplied by INT8 activation vectors using x86_64 AVX2 SIMD vectorization.
- **Measured Results:**
  - **Storage:** Footprint reduced by $75\%$ ($0.25$ bytes/weight vs $1.0$ byte/weight for INT8).
  - **L1/L2 Cache Speed:** Reached $12.91\text{ GFLOP/s}$ vs INT8 AVX2 baseline of $17.15\text{ GFLOP/s}$ ($75.3\%$ speed ratio).
- **Confounder:** SIMD `VPSHUFB` bit-shuffle decode instruction overhead neutralizes memory bandwidth savings when operating within L1/L2 cache boundaries.
- **Verdict:** Falsified for CPU MatVec execution speed in cache; retained strictly as a bandwidth-efficient storage and interchange format.

### 2.4 Software Radix Addition Benchmark (`experiments/radix_comparison/`) (H01, H02)
- **Source Pin:** `experiments/radix_comparison/benchmark.cpp`.
- **Workload:** 10,000,000 additions executed in a tight loop comparing software tryte addition (4 trits packed in 8 bits) against native 64-bit binary ALU addition.
- **Measured Results:**
  - Native 64-bit Binary Addition: $1.1\text{ ns}$ per operation.
  - Software 4-Trit Tryte Addition: $11.7\text{ ns}$ per operation ($10.6\times$ slower).
  - Software Un-Grouped Trit Addition: $105.3\text{ ns}$ per operation ($95.7\times$ slower).
- **Verdict:** Software CPU ternary arithmetic optimization is formally **FALSIFIED and FROZEN (STOP)**.

### 2.5 Hardware Feasibility & Storage Evidence Assessment (Inv 07 & Inv 10A) (H01, H05)
- **Investigation 07 (Hardware Feasibility):** Synthesized Verilog RTL (`rtl/core/t81_top.sv` at `834521d4e6b37cf8c871b1ac64af449ff6493b7d`). Findings confirmed that RTL maps trits to 2-bit binary signals.
- **Investigation 10A (Physical Storage Evidence):** Corrective disposition:
  > **PHYSICAL EVALUATION BLOCKED — MATCHED CHARACTERIZATION DATA UNAVAILABLE.**
- **Scientific Impact:** Prevents converting theoretical radix density ($\log_2 3 \approx 1.585$) into claims of physical silicon hardware superiority without matched semiconductor fabrication measurements.

### 2.6 Accountable Computation Precursor & Baseline-X (H07)
- **Sources:** [bounded report](../../examples/governance/accountable-computation/REPORT.md), [Protocol 001 proposal](../../research/experiments/research_001/RESEARCH_PROPOSAL.md), [claim register](../../research/experiments/research_001/CLAIM_REGISTER.md), and [draft RFC-00D4](../../spec/rfcs/RFC-00D4-accountable-decision-bundle.md).
- **Actually tested:** Three **local precursor** arms: A used conventional local mechanisms, B reused existing T81 paths, and C used experiment-local integration. These were **not** the specified Python/FastAPI/Postgres/OPA, T81VM, and Wasmtime/SQLite/Sigstore deployment arms.
- **Reported negative-case observations:** Unauthorized result creation was **0/150 in A**, **90/150 in B** and **0/150 in C** under the report's defined cases. The B authorization failures are negative evidence to preserve. The local detached verifier met its bounded sub-second target, but no external host-trust, physical side-effect, or cross-platform guarantee follows.
- **Unresolved:** The full Wasmtime/OPA comparison, 10× complexity/latency claim, concurrent revocation and RFC-00D4 conformance. The report explicitly calls the broader architectural outcome **INCONCLUSIVE**; CLM-03/04 remain `UNDER_ACTIVE_TEST`.
- **Interpretation:** A runtime-agnostic evidence protocol is a plausible research direction, **not** an established comparative equivalence or an adopted RFC from this packet.
### 2.7 Adaptive Representation Tiering (H04 & H04-R01)
- **Source Pin:** `docs/research/continuity/H04_RADIX_ADAPTATION_DISCRIMINATOR.md` and `docs/research/continuity/probes/storage_boundary.py`.
- **Setup:** Formal $2\times2$ factorial matrix (Fixed Binary, Adaptive Binary, Fixed Ternary, Adaptive Ternary) decoupling radix representation from dynamic adaptation.
- **Measured Results:** Mathematical model proves ternary requires specific physical element cost thresholds ($C_3/C_2 < \log_2 3 \approx 1.585$) to compete, but finite capacity quantization overhead creates counterexamples (e.g., $M=256$, $C_3/C_2=1.5$ requires 6 trytes = 9 cost units vs binary 8 bits = 8 cost units).
- **Verdict:** Conditional mathematical model support; physical advantage open.

### 2.8 AI-Assisted Research Methodology (H08)
- **Source Pin:** `docs/research/continuity/SESSION_HANDOFF.md` and `docs/research/continuity/MASTER_CONTINUITY_CHARTER_v1.0.md`.
- **Setup:** Auditing prompt provenance, AI generated claims, error rates, and session handoffs across iterative research cycles.
- **Verdict:** Methodological process tracking prompt-to-code provenance and session continuity established.

---

## 3. Reproduction Commands

The following are **suggested reproduction commands, not executed during this documentation correction**. Under the normal Ninja/CMake layout, the two experiment executables reside in their experiment build directories. Verify the exact build configuration and prerequisites before interpreting results:

```bash
# 1. Build release binaries with test flags enabled
cmake -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DT81_BUILD_TESTS=ON
ninja -C build t81 t81_radix_comparison t81_packed_ternary_matvec

# 2. Run radix addition performance benchmark (H01, H02)
./build/experiments/radix_comparison/t81_radix_comparison

# 3. Run 2-bit packed ternary MatVec benchmark (H03, H06)
./build/experiments/packed_ternary_matvec/t81_packed_ternary_matvec

# 4. Run exact float conversion audit oracle
python3 experiments/float_conversion_audit/test_oracle.py

# 5. Execute full research regression suite
python3 scripts/ci/run_research_regressions.py --build-dir build
```

---

## 4. Unsupported Claims That Must Never Be Repeated

Agents, maintainers, and publications must strictly avoid repeating these unsupported assertions:

1. **"T81's software ternary SWAR vectors accelerate AI inference on binary CPUs."**
   *Correction:* Unpacking 2-bit tryte fields in SIMD vector units imposes a instruction decode tax that limits execution speed to $75.3\%$ of INT8 AVX2 in cache.
2. **"TISC bytecode is inherently more compact than WebAssembly."**
   *Correction:* Investigation 09-E1 proved TISC binary artifacts are $7.898\times$ larger than conforming WebAssembly binaries.
3. **"T81 operates on physical ternary microprocessor hardware."**
   *Correction:* No physical 3-state hardware exists in the repository. All execution relies on binary software emulation or 2-bit binary RTL signals.
4. **"Accountable computation requires a custom VM" or "Wasmtime + OPA was already proven equivalent."**
   *Correction:* Both comparative claims remain **UNRESOLVED**. The [precursor](../../examples/governance/accountable-computation/REPORT.md) did not execute the full Wasmtime/OPA deployment arm; [CLM-03/04](../../research/experiments/research_001/CLAIM_REGISTER.md) are under active test.

---

## 5. Key Discriminating Experiments

To separate genuine radix or representation effects from conventional software engineering optimizations, future research must prioritize:

1. **H04-R02 independent verification:** The [four-arm packet](../../research/experiments/h04_r02_adaptive_representation/HANDOFF.md) already reports completion and a conditional negative result on binary-encoded trits. Inspect its oracle, traces, units and source provenance before considering reproduction or a distinct follow-up. **Do not reconstruct the completed experiment as new work.**
2. **Track F Determinism Tax Measurement:** Measuring the exact execution overhead of bit-exact soft-float transcendentals ([RFC-0030](../../spec/rfcs/RFC-0030-deterministic-math-subsystem.md)) versus native host `libm` across x86_64, ARM64, and WebAssembly targets.

---

## 6. Evidence interpretation correction — 2026-10-31

This is a **non-normative correction to the interpretation of earlier Tier A and H04-R02 summaries**, not a new experimental run. This update inspected repository text but did **not** independently replay the experiments; older table labels indicate the originating packet's historical report, not validation by this update.

**H04-R02:** Consult [CORRECTED_RESULTS.md](../../research/experiments/h04_r02_adaptive_representation/CORRECTED_RESULTS.md) and its independent oracle/audit before drawing a scientific conclusion. The reported conditional abstract-cost result for `boundary_oscillation`, with 10-bit Tier-0 control at `r=1.60`, is **AT=1210 versus AB=1250**, so AT is lower in that specific modeled case; the reported crossover is `5/3`. The 6-trit codec and 10-bit binary capacity are not equal native-capacity controls. The original methodological inference received **Classification D** due to metadata-scaling, arithmetic and comparator issues. Neither a universal negative nor generalized ternary/hardware advantage follows. Earlier descriptions of a *conditional negative outcome* remain dated source characterizations and must not suppress this corrected conditional counterexample.

**Archaeology provenance:** [#653](https://github.com/t81dev/t81-foundation/pull/653) remains under review. A file in `experiments/`, `tests/` or any other path is **not** Tier A by location, test-name, or successful historical prose. Verified execution requires source/commit identity, command and configuration, toolchain/environment, input identity, captured outputs/exit status, bounded scope and independent-replay status. If one of these is absent, mark the receipt missing and classify conservatively. As checked on #653 head `2229abf23b5f8618eca7a532e71966b32e79eb98`, `CLM-003` still repeats the unsupported universal-negative wording, so #653's scientific summary is **not accepted**. Its classifier and generated count repair still require fresh independent validation.

**ADM-2 engineering:** Codex reported local Candidate A `0c22ac3` and Candidate B `826887b` as macOS ARM64 focused-tested, not published or merged. The complete experimental inference engine compiled as a translation unit in C++20 and C++23, but model request delivery failed due to inherited worker lifecycle/queue path defects. Compiler success, isolated header checks, queue sanitizer results and source-compatible `SnapshotRef` are **not** production inference, distributed determinism, a full ABI audit or Linux/Windows validation. See the local Codex-authored `ADM2_BASELINE_RECOVERY.md` when available; its results are author-reported and not independently rerun in this continuity edit.

---

## 2026-10-31 evidence addendum — local candidate status

An operator reported ADM-2 local branch validation: `repair/adm2-baseline` (two selected CTests), `repair/adm2-m1` (five selected CTests), and engine translation-unit compilation on macOS ARM64. Neither local branch was pushed or merged in that report. **Evidence classification: unverified operator report**, not independent reproduction, complete CI, or performance measurement. No earlier negative result, H01 physical blocker, H04-R02 conditional outcome, or CMP3 evidence disposition is superseded.

---

## 2026-10-31 synthesis update: accepted correctness versus unresolved advantage

### H04-R03 Phase B (commit-scoped acceptance)

[PR #658](https://github.com/t81dev/t81-foundation/pull/658) contains an independently accepted **deterministic-correctness** implementation at exact SHA `983e258ed4b57b4cd6e010f036c1eb8656856e88` (acceptance [record](https://github.com/t81dev/t81-foundation/pull/658#issuecomment-6552493684)). Reported acceptance gates: 96 configurations / 1,896 random-access queries, 200 malformed-frame cases, 12 arm/vector witness combinations with 2,916 full-domain single-symbol checks, and 17/17 deterministic tests passing. The later PR head `0a48054510e79e753d5152ccb3f9f130c17bbafd` changed witness commentary and validation reporting, not codec logic, according to the [integration assessment](https://github.com/t81dev/t81-foundation/pull/658). **This is not throughput, PMU, native ternary silicon, compactness superiority, or Phase C authorization.** H04-R02's Classification D remains unchanged. Integration is separately blocked by broader required CI failures as reported in the integration assessment; refresh before using that status.

### Comprehensive assessment boundary

The provisional comprehensive assessment is a **secondary synthesis**, not a replacement for canonical experiment packets. Its defensible high-level conclusion is: substantial experimental systems engineering has been achieved, while generalized ternary advantage has **not** been demonstrated. Keep the historical Hanoi arithmetic failures, TISC/Wasm artifact ratio, H01 physical-characterization blocker, H06 scoped hardware comparisons, H07 conventional comparator gap, and H08 matched-methodology-study gap visible.

### PR #660 baseline-assessment evidence warning

[PR #660](https://github.com/t81dev/t81-foundation/pull/660), head observed `114a5ef82960366d2326dc8d404ef4fcbe3da4ff`, is **open and not independently accepted** as of this dated observation. Codex reviewed preceding head `aa8fe207ceacfc08dd0364cd48c6bd8a612d44a7` and flagged benchmark family attribution, oracle-versus-independent-reproduction tiering, RFC implementation overclaims, invalid source/test paths, inconsistent counts, and incomplete extraction reproducibility. A [bounded correction directive](https://github.com/t81dev/t81-foundation/pull/660#issuecomment-6552761518) requests reconciliation. Do not promote provisional counts (including six claimed Tier 4 families or implementation maturity totals) into established facts without a final-SHA independent audit. **CTest declarations are not passed executions; mathematical oracles are not independent workload reproduction.**

---

## 2026-11-01 AIOPT-001 M1/M2 evidence boundary

- **M1 [#665](https://github.com/t81dev/t81-foundation/pull/665):** source-reported finite correctness checks for a 4-trit fixed-catalog exact match. The 40 distinct singleton patterns reduce to an ordinal membership/range test; no AI-guided advantage, performance gain, or independent-person replication established. [#666](https://github.com/t81dev/t81-foundation/pull/666) and [#667](https://github.com/t81dev/t81-foundation/pull/667) retain scientific/reconciliation gates.
- **M2 [#669](https://github.com/t81dev/t81-foundation/pull/669):** merged design assessment comparing wildcard matching, adaptive representation and ternary GEMV; comparative rankings are planning judgments, not measurements or approval.
- **M2 [#673](https://github.com/t81dev/t81-foundation/pull/673):** seven P1 protocol blockers include workload observability, trace adaptation opportunity, canonical representation grammar, comparator/heuristic fairness, binary attribution, statistical specification, and threshold/governance gates.
- **M2 [#674](https://github.com/t81dev/t81-foundation/pull/674):** Jules proposed modular polynomial evaluation, but its earlier numerical timing/oracle predictions and guaranteed crossover assertions were unmeasured and subsequently qualified. Horner versus sparse indexed evaluation changes algorithm as well as format.
- **Current [#672](https://github.com/t81dev/t81-foundation/pull/672):** candidate polynomial design only; no validated result, no frozen protocol, no execution. The historical H04-R02 conditional `AT=1210 U < AB=1250 U` at r=1.60 remains **symbolic**, not a CPU speedup. Historical negative CPU packed-ternary comparisons remain workload-specific.

**Evidence verdict:** `M2_RESEARCH_QUESTION_REFINEMENT_REQUIRED — NO MEASURED ADVANTAGE`. Never elevate draft hypotheses, review estimates, or documentation edits to measured evidence. Distinguish S (adaptive representation), A (algorithm selection), T (ternary-specific attribution).

---

## 2026-11-05 CPA-001 through CPA-005 Cross-Profile Architecture Evidence

### 1. Program and Oracle Artifacts
- **Canonical Program Artifact:** A 351-byte frozen binary (`experiments/cpa004/program.raw13`) containing 27 records of 13 bytes each.
  - SHA-256 Digest: `b0649777cfa1c9e0fa1febb8bdfb1191c5cd3deea0d313791a4a32d5f207c80b`.
  - Hex stream: `program.hex` (SHA-256 `0053d1c83e21dd1f0e77eaaa90fdf36d89f69821d5b583bcee61347c723d43fb`).
- **Mathematical Oracle:** Independently derived using host Python integers, rational truncation, and exact little-endian hash formulas (`check.py`, `oracle.py`). Oracle state was frozen **before** hosted or guest execution.
- **Contract & Admitted Opcodes:** Pinned contract SHA-256 `851650fd5136fe6c8f67b924f7721f73beec54e6078b9e841261bc277170705d`. Admitted 17 instructions: Halt (1), LoadImm (2), Load (3), Store (4), Add (5), Mul (7), Div (8), Mod (9), JumpIfZero (11), Cmp (15), TNot (18), TAnd (19), TOr (20), TXor (21), JumpIfNotZero (25), Trap (28, sentinel only), JumpIfNegative (60). All 17 opcodes agree across headers and registries and reside in the `< 174` capability-frozen band.

### 2. Dual-Profile Execution Results
- **Hosted Execution (T81VM Profile):** Three fresh processes executed `experiments/cpa004/hosted_observer.cpp` with zero differing fields. Raw output stream uncompressed SHA-256: `e26c41cd709c87213904e5bfe11d3b6f20fc7124f2350e6714d9806f95cec30a`.
- **Freestanding Execution (Axion OS Profile):** Three fresh QEMU AArch64 boots executed `ternaryos/hal/cpa004_evaluator.cpp` after UEFI `ExitBootServices` on `cortex-a57` with zero differing fields. Raw output stream uncompressed SHA-256: `275b59c474731a398aada903e50ab477a1bf056abff411a8b6630ab5da68946f`. Executed EFI image SHA-256: `4b03971e3207205e123e3c3a08ca1da65fd8965d3f339f3cacd092eebd765ab9`.
- **All 25 State Boundaries Matched:**
  - Initial state plus 24 instruction steps compared.
  - Final State: PC=27, SP=283, global `halted=true`. Trap instructions (PCs 18, 20, 23) successfully skipped.
  - Register verification: All 81 registers (R0–R80) matched across value payloads and type tags. Key results: R43=1, R44=-1, R45=1, R46=-1; R49=162; R50=161, R51=161; R53=-3, R54=-1.
  - Memory verification: All 1,563 logical memory words matched (e.g., MEM[81]=161, MEM[82]=-1, MEM[83]=-3).
  - Flags and System Registers: Flags `(Z=false, N=true, P=false)`; R75=24, R76=2110228405636142087, R77=1353750679943106816, R78=0, R79=0, R80=0.
- **Resource Footprint & Safety:**
  - Evaluator static machine storage: 14,816 bytes.
  - Evaluator frame: 128 bytes. Stack headroom: > 1 KiB reserved under 32 KiB workspace.
  - Explicit checks remained active under `NDEBUG`. Deliberate wrong expectation failed with exit 1.

### 3. Evidentiary Distinctions
- **Committed vs Local Evidence:** CPA-004 raw evidence and evaluator are committed on branch `origin/experiment/cpa004-freestanding` (commit `b803bf916a1b1e44129f3a07abf96fa6103c51fc`) on base `803075e9f7e36ed4b5318a8d2ddaacf62ae0a7e4`. CPA-005 represents local/continuity synthesis (without unverified remote git commits). PR #709 is confirmed unmerged/not present on remote.
- **Reproduced Experiment vs Independent-Person Replication:** The mathematical derivation and execution switch were developed by the same agent lineage (Codex); this is a reproducible, verified experiment, not an independent third-party replication.
- **Tested Snapshot vs Current `main`:** The tests were executed against base `803075e9f7e36ed4b5318a8d2ddaacf62ae0a7e4`. Current `main` is at `ea6d031a8117341fe03013cc9d5473de1b07727d`.
- **Architecture Working vs Ternary Advantage:** Bit-exact cross-profile execution proves the computational architecture works; it does not prove ternary superiority in performance, energy, or area over binary.

---

## 2026-11-05 CPA-006 bounded conformance and ISA-001 evidence boundary

**CPA-006:** [PR #710](https://github.com/t81dev/t81-foundation/pull/710) merged to `experiment/cpa005-integration-base` at `514fa17cf5629a7aea9ebb1b035f01f3ef7687f3`; reviewed head `efecab7902ebf8ba1ee560d93e0fd5a6050a2d9e`, merged tree `f8f01f58901bfd9a57446a97df98bb8d481da022`. [Acceptance report](https://github.com/t81dev/t81-foundation/blob/514fa17cf5629a7aea9ebb1b035f01f3ef7687f3/experiments/cpa006/README.md). Reported **PASS — BOUNDED CONFORMANCE**: 19/19 frozen-oracle cases, 57 fresh hosted runs, 57 fresh QEMU boots, 1,190 validated state records; 7 normal Halt, 8 runtime trap, 3 admission rejection and 1 budget-exhaustion cases. Default-off isolation, sanitizers and deliberate negative controls passed. The acceptance report is evidence of the reported run, **not an independently repeated run by this documentation update**. C01's metadata references cancellation not actually exercised by its case; do not expand coverage claims. Historical staging inconclusives and negative findings remain unchanged.

**ISA-001:** Codex reported a read-only source/identity audit, **READY FOR MAINTAINER DECISION**. No new execution or Commons validation was performed. Its checked source identities on main `7afa4f1a424be6c65fab28f8e5bcf4fddc3ef762` match the CPA baseline for VM, encoding, opcode header and principal TISC specification files. It reports preservation of 882 CPA-006 manifest entries and 163 CPA-005 archived entries by hash and size; these establish *content identity*, not independent scientific validity. The original CPA program SHA-256 remains `b0649777cfa1c9e0fa1febb8bdfb1191c5cd3deea0d313791a4a32d5f207c80b`.

**Semantic conflicts remain open:** direct vs indirect Load/Store; immediate vs register-derived branch targets and register vs FLAGS JZ/JNZ predicates; TXor wrapped difference vs ambiguous documentary 'sum'; 174 core capability-frozen byte values vs 209 registry interpretations vs 244 named header values, including conflicting TVecSub/SWAR extension assignments. Header values occupy 0–220 and 224–246; undefined bytes 221–223 and 247–255. The CPA experiments exercise an admitted 17-opcode profile and do **not** resolve normative authority or general conformance. Optional LLVM/MLIR lowerings were source-inspected, not executed, and cannot inherit CPA parity.

**Scientific classification:** Executed bounded cross-profile correctness is a positive Track F result; ternary-vs-binary advantage remains an open Track R question. No energy, physical ternary device, universal optimization, or production-OS conclusion is authorized.

---

## 2026-11-30 Hold Reevaluation, `H07` Closure & Self-Hosting Sprints 1–3 Evidence Boundary

**Scope:** Non-normative summary of post-`2026-11-08` evidence recorded on `origin/main` (`356a3678c`) plus local Tier A targeted runs on the `cursor/self-hosting-ternary-ai` branch (`4aa043730` + working tree, pre-#925; merged to `main` as `fc1c8800b`, so the runs are no longer "unmerged"). Preserves all negative historical results (`Hanoi`, `TISC/Wasm`, `10.6×` tryte add, `75.3%` in-cache AVX2 MatVec, `cpu_dualrail_unpack`, `AIOPT-001-M1`).

1. **`H07` Governed Execution Comparison (`#906`, Closed as `PARTIALLY SUPPORTED (REGIME-BOUNDED)` on `main`):**
   - **Matched Arms (`Apple M2 arm64`, [H07_WASMTIME_OPA_COMPARISON.md](../research/H07_WASMTIME_OPA_COMPARISON.md)):** T81 `v2.3.0` vs `Wasmtime 51.0.0 + OPA 1.23.0 + OpenSSL 3.6.2`. Both achieved `100%` (`3/3`) fail-closed fault rejection.
   - **Observed Tradeoff:** T81 measured smaller deployed binary/runtime footprint (`5.48 MB` vs `83.36 MB`), smaller daemon RSS (`3.38 MiB` vs `40.14 MiB`), and lower p99 policy tail latency (`298 µs` vs `446 µs`); Wasmtime+OPA measured **`18.4×` faster pure compute** (`8.52 ms` vs `157.11 ms`) and **`3.1×` faster cold start** (`54.23 ms` vs `168.22 ms`). Observed T81 integration wins come from single-binary C++23 runtime/policy packaging, **not** ternary arithmetic speed.
2. **Formal Hold Reevaluation (`#913`, `archive/records/audits/2026-11-29-hold-reevaluation/`):**
   - Explicitly preserves all five holds intact: `F01-HOST-BOLQ-v1` (`M1–M6 STOP`), `SCG-08 Gate 2` (`NO-GO` even after `#859` Gate 1 warning cleanup), `H01`/Investigation 10A (`BLOCKED`), `AXION-AI-001` (`HD01–HD06`), and `T81-AIOPT-001 M2` (`EXECUTION_BLOCKED`).
3. **Branch `cursor/self-hosting-ternary-ai` (`4aa043730` + working tree, Tier A Local Targeted Runs; pre-#925, now merged as `fc1c8800b`):**
   - **C++ Targeted Verification:** `12/12` CTest targets pass (`tisc_opcode_matrix_test`, `t81_vm_tloadhash_*`, `t81_vm_tensor_shape_faults_test`, `t81_vm_value_ops_boundary_test`, `t81_jit_test`, `jit_trace_equivalence_test`, `jit_tensor_trace_equivalence_test`, `vm_jit_per_instruction_policy_test`, `t81_vm_tier_promotion_test`, `t81_vm_rfc0034_ternary_native_test`, `t81_cli_contract_test_runner`), plus freeze integrity (`209` opcodes, `54` ordinals, `git diff include/` empty).
   - **Sprint 1 (`tests/e2e/test_native_ternary_inference.py`):** Synthetic BitNet-shape `SBDR1T2D` model in `Tier6` `T81VM` (`predicted_tokens: [56, 49]`, `zero_trit_pct: 79.98%`, `vm_dualrail_sparse128_blocks_skipped: 7872`, `repeat_sha3_identical: true`, `execution_sha3_512: 5ee56ee6...`).
   - **Sprint 2 (`tests/e2e/test_sprint2_ai_codegen_and_quantize_gate.py`, `tools/auto_quantize_gate.py`):** `TiscGraphCompiler` repaired `10/10` intentional TISC graph faults via `t81.verify_subgraph`; `auto_quantize_gate.py` measured `perplexity_ratio: 0.844746`, `token_agreement: 1.0`, `zero_trit_pct: 80.01%`, `sparse128_blocks_skipped_tx: 8064`, verified `ERR_QUALITY_GATE_FAILED` & `ERR_POLICY_HASH_DENIED`, and sealed a `trit: 1` `t81.tx_commit`.
   - **Sprint 3 (`tests/e2e/test_sprint3_self_hosting_bootstrap.py`, `examples/self-hosting-loop/bootstrap_loop.py`):** Synthetic pinned model executed in `T81VM` (`token: 21`), selected peephole + guard-fusion optimization reducing a synthetic TISC graph `261 -> 201` instructions (`-60`: `30` `OP_NOP`, `15` `OP_CHK_SHAPE`, `15` `OP_AX_VERIFY`), verified fail-closed denials (`ERR_IMMUTABLE_POLICY_ROOT`, unpinned `ERR_POLICY_HASH_DENIED`), committed (`trit: 1`, `sparse128_blocks_skipped: 8064`), and verified `t81 receipt export` Ed25519 offline proof + 1-byte tamper rejection.
   - **Evidentiary Boundary:** These runs verify deterministic pipeline mechanics on synthetic fixtures on an unmerged branch (`macOS arm64`); they do **not** claim production readiness, physical ternary silicon advantage, or general LLM reasoning superiority.

---

## 2026-12-29 substrate kit and repository refresh evidence boundary

1. **Substrate conformance kit (engineering correctness):** The [kit](../../research/experiments/ternary_substrate_kit/README.md) checks T81 arithmetic against a 4,388-vector corpus. On macOS arm64 the C++ runner passed scalar 660, `T81BigInt` 2646, `T81Int` 840, packed 242, and `bigint_canonical_str` 1816. The frozen `T81BigInt::str()` still differs from canonical balanced ternary on 691 negative results. The kit is self-authored and says nothing about performance, energy, or hardware.
2. **ARCH-003 watch (observation only):** [`ARCH003_EXTERNAL_EVIDENCE_WATCH.md`](../research/continuity/ARCH003_EXTERNAL_EVIDENCE_WATCH.md) tracks external evidence. `HOST_CLOCK_ENFORCEMENT_BLOCKED` stands.
3. **H07 documentation sync:** [`HUMAN_AI_RESEARCH_INITIATIVE.md`](../research/HUMAN_AI_RESEARCH_INITIATIVE.md) now matches the register's closed H07 disposition and keeps the earlier wording as superseded.
4. **Repository refresh verification:** Targeted local runs on macOS arm64 covered the Dual-Rail, numeric format, MCP, and CLI contract tests, `stranger_proof` with a fresh `_t81`, and the governance checks. Hosted [AI Experiments CI run 52545310021](https://github.com/t81dev/t81-foundation/actions/runs/52545310021) passed. The final PR `#993` head passed [T81 Foundation CI run 52578210130](https://github.com/t81dev/t81-foundation/actions/runs/52578210130) and [CodeQL run 52578210163](https://github.com/t81dev/t81-foundation/actions/runs/52578210163).
5. **AI usage perception:** `ai_usability_eval.py` passed 26 of 26 scripted trials locally on macOS arm64. The inspection of agent-facing friction is in [T81_STATUS_2026-12-29_POST_PR993.md](history/T81_STATUS_2026-12-29_POST_PR993.md). No live model was evaluated.

```bash
cmake --build build --target t81_substrate_kit_runner -j4
ctest --test-dir build -R t81_substrate_kit --output-on-failure
python3 -B tests/python/test_initiative_reconciliation.py
python3 scripts/architecture/check_dependency_firewall.py
```

---

## 2026-12-30 Evaluation & Sync Verification (`fix/eval-correctness@bdd7b4541`)

**Scope:** Local macOS arm64 engineering verification on unmerged branch `fix/eval-correctness` (`bdd7b4541`, stacked on `origin/main@56ec261d6`). No new scientific hypothesis was tested; all H01–H08 dispositions and active holds remain unchanged.

1. **Targeted C++ tests (Tier A reproduced):** Built `t81`, `t81_dualrail_avx512_kernel_test`, and `t81_cli_model_resolve_hf_test` (`-j4`). `t81_dualrail_avx512_kernel_test` passed; `t81_cli_model_resolve_hf_test_runner` (invoked with `$<TARGET_FILE:t81>`) passed.
2. **Defect caught (Tier A reproduced):** `ctest --test-dir build -R 't81_cli_model_resolve_hf|t81_dualrail_avx512'` failed on test `#340` `t81_cli_model_resolve_hf_test` (`argc >= 2` failure at `tests/cpp/cli_model_resolve_hf_test.cpp:111`) because `tests/CMakeLists.txt` registers the executable both in the zero-arg auto-test list and as `t81_cli_model_resolve_hf_test_runner`.
3. **Targeted Python suites (Tier A reproduced):** `PYTHONPATH=tests/python T81_BIN="$PWD/build/t81" python3 -m unittest` across `test_eval_correctness.py`, `test_mcp_client.py`, `test_hf_local_example.py`, `test_llama_opt_in.py`, `test_onnx_opt_in.py`, `test_ternaryos_cli.py`, and `test_substrate_contracts.py` ran **61 tests** (`59` passed, `2` skipped for default-OFF opt-in runners, `0` failed).
4. **Architecture & continuity validators (Tier A reproduced):** `validate_current_state.py`, `check_architecture_coherence.py`, `check_architecture_targets.py`, `check_dependency_firewall.py` (0 waivers, 0 violations), `check_legacy_paths.sh`, `refresh_architecture_visualization.py --check`, `validate_architecture_visualization.py --drift-check` (0 missing paths, 0 stale lines), `check_ai_status_doc_freshness.py`, and `check_cli_docs_parity.py` (`topics=31`) all passed.
