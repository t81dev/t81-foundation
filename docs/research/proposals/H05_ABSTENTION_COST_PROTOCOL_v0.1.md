# H05 Abstention-Cost Protocol v0.1 (Draft)

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [H05 Abstention-Cost Protocol v0.1 (Draft)](#h05-abstention-cost-protocol-v01-draft)
  - [1. Motivation](#1-motivation)
  - [2. Formal claim](#2-formal-claim)
  - [3. Arms](#3-arms)
  - [4. Workload (preregister before any run)](#4-workload-preregister-before-any-run)
  - [5. Metrics (primary and forbidden)](#5-metrics-primary-and-forbidden)
  - [6. Falsifier and stopping rule](#6-falsifier-and-stopping-rule)
  - [7. Evidence requirements](#7-evidence-requirements)
  - [8. Non-goals](#8-non-goals)
  - [9. Successor protocols (out of scope here)](#9-successor-protocols-out-of-scope-here)
  - [10. Present disposition](#10-present-disposition)

<!-- T81-TOC:END -->


**Status:** Draft protocol — **not authorized for execution**  
**Parent hypothesis:** `H05` (three-state primitive vs equivalent Boolean implementation)  
**Child id (proposed):** `H05-R01` — abstention cost of first-class trit `0` vs a two-channel Boolean encoding  
**Release lane:** Compatible `4.x` documentation only. Does **not** bump locks, thaw `TISC v1.9.0`, or authorize a harness.  
**Authority:** Writing this file grants no measurement, merge, hold lift, or RFC acceptance.

---

## 1. Motivation

Binary hosts already won every closed software-arithmetic comparison in this repository (tryte add, packed MatVec vs INT8, `SCG-08` Option A limb `W_ops`). The ternary property that remains load-bearing in the substrate is Axion’s decision alphabet `{-1, 0, +1}`:

| Trit | Meaning in Axion / MCP paths |
| :--- | :--- |
| `+1` | Allow / commit / side effect permitted |
| `0` | Quarantine / defer / abstain — **no side effect** |
| `-1` | Deny / error — fail closed |

Boolean policy has two outcomes. Encoding the same three outcomes requires a second channel, a sentinel value, or a fail-open default. This protocol asks whether that encoding cost is measurable as **missed-abstention faults** and **artifact bytes**, not as GOPS.

This is an `H05` system-cost question. It does **not** reopen closed `H07`, Option A, ALU, or MatVec regimes.

---

## 2. Formal claim

Under a fixed workload of policy decisions that includes intentional abstention cases, a first-class three-state Axion evaluation produces fewer missed-abstention faults and fewer total policy/receipt artifact bytes than an equivalent Boolean two-channel encoding that must reconstruct abstention from `(allow, deny)` or `(decision, quarantine_flag)` pairs, when both arms:

- share the same decision set and threat model,
- fail closed on malformed input,
- charge conversion and second-channel bookkeeping to the Boolean arm,
- and are scored only on fault count and byte cost (not latency or throughput).

---

## 3. Arms

| Arm | Encoding | Notes |
| :--- | :--- | :--- |
| **T** (treatment) | Native Axion trit `{-1, 0, +1}` via existing `.apl` / `t81.policy_preflight` path | Uses implemented substrate; no new opcodes. |
| **B** (control) | Boolean primary decision plus an explicit secondary abstention/quarantine channel | Must represent the same three outcomes. Sentinel-in-one-bool encodings that collapse `0` into deny or allow are **invalid controls**. |

Equivalence rule: for every fixture, both arms must admit the same final side-effect set (writes committed iff trit would have been `+1`).

---

## 4. Workload (preregister before any run)

A fixed fixture set of at least 30 cases, frozen before execution:

1. Clear allow path (`+1`)
2. Clear deny path (`-1`)
3. Explicit quarantine / defer (`0`) with no host materialization
4. Ambiguous / incomplete evidence that **must** abstain
5. Malformed policy / path that must fail closed (`-1`)
6. Tamper / drift cases where commit would be unsafe (`0` or `-1` as declared)

Each case records: expected trit, expected host side effects (none unless `+1`), and expected Boolean two-channel pair.

---

## 5. Metrics (primary and forbidden)

**Primary**

1. **Missed-abstention fault count:** cases where the arm produced a side effect or allow when the oracle required `0`, or collapsed `0` into deny without recording quarantine.
2. **Artifact byte cost:** total bytes of policy evaluation records + receipts + secondary-channel metadata required to reconstruct the three-way outcome for offline audit.

**Secondary (reported, not decisive)**

- Distinct schema field count needed to round-trip the three-way outcome.
- Human-readable reason string length (diagnostic only).

**Forbidden as primary metrics**

- Latency, throughput, RSS, GOPS, or any CPU ternary arithmetic score.
- Re-running `H07` Wasmtime+OPA or `SCG-08` Option A campaigns under this protocol id.

---

## 6. Falsifier and stopping rule

**Falsifier:** Arm B matches or beats arm T on both primary metrics after charging second-channel bytes, on the frozen fixture set.

**Stopping rule (preregistered):**

- If arm T does not reduce missed-abstention faults by at least 1 on the frozen set **and** does not reduce artifact bytes by ≥ 5% vs arm B → disposition **NOT SUPPORTED** for this workload.
- If arm T wins on faults but loses on bytes (or vice versa) → **INCONCLUSIVE / REGIME-BOUNDED**; do not promote a general ternary advantage.
- Any protocol change after seeing measurements → run invalid; require a new versioned protocol.

---

## 7. Evidence requirements

Before execution is lawful, a separate maintainer authorization must name:

1. Exact protocol file revision (this document’s commit SHA)
2. Fixture archive identity (`SHA3-512`)
3. Host OS/arch
4. Commands that will be run
5. Trial budget (single pass over the frozen set unless otherwise signed)

Raw outputs must retain per-case trit/pair, side-effect trace, and byte totals. Negative and inconclusive outcomes stay in the record.

---

## 8. Non-goals

- No harness, benchmark binary, or CI job in the same change that only drafts this protocol.
- No `include/t81/**` edits, opcode changes, or `PUBLIC_API_LOCK` bump.
- No silicon / Investigation 10A claims.
- No Option B packed-tryte campaign.
- No revival of `T81-AIOPT-001` M2 or Candidate C.
- No `v5.0.0` tag from this draft.

---

## 9. Successor protocols (out of scope here)

After this protocol is either accepted for execution or closed:

1. **`H02` signed-rounding** — rounding-error only; conversion charged; throughput forbidden.
2. **`H06` BitNet/INT2 control** — Dual-Rail/`SBDR1T2D` vs a competent BitNet or INT2 kernel at equal task accuracy; decode and zero-skip charged. Not a revival of AIOPT M2.

One campaign at a time.

---

## 10. Present disposition

**DRAFT / EXECUTION UNAUTHORIZED.**

Next lawful act: maintainer review of this protocol text, then either (a) sign a bounded execution authorization naming the SHA and fixtures, or (b) refuse/revise the protocol. Documentation alone does not authorize a run.
