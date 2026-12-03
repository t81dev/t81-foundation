# Apple M2 Packed-Ternary Device Probe Receipt Template

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Apple M2 Packed-Ternary Device Probe Receipt Template](#apple-m2-packed-ternary-device-probe-receipt-template)
  - [0. Commands the owner runs on the Apple M2 Mac](#0-commands-the-owner-runs-on-the-apple-m2-mac)
  - [1. CPU oracle comparison (`64×256`, tolerance `<= 2e-2`)](#1-cpu-oracle-comparison-`64×256`-tolerance-`<=-2e-2`)
  - [2. Core ML planner assignments](#2-core-ml-planner-assignments)
  - [3. Preserved negative controls](#3-preserved-negative-controls)

<!-- T81-TOC:END -->


**Date:** `<YYYY-MM-DD of the M2 run>`  
**Status:** Non-normative scoped software measurement template for the **Apple M2 device probe** (`examples/research/packed-ternary-devices/`). This is **not** T81-AIOPT-001 M2. T81-AIOPT-001 M2 stays **`EXECUTION_BLOCKED`**. This template does **not** establish universal ternary hardware superiority or production readiness. It preserves the active holds `F01 M1–M6 STOP`, `SCG-08 Gate 2 NO-GO`, `H01`/10A `BLOCKED`, `AXION-AI-001 HD01–HD06`, and `T81-AIOPT-001 M2` `EXECUTION_BLOCKED`.  
**Host:** `<host.description from the stack JSON. Do not write "on this M2" unless that string is the chip the probe recorded.>`  
**Git SHA:** `<git_sha from the stack JSON>`  
**Tools:** Python `<tools.python>`; coremltools `<tools.coremltools or null>`; Metal available `<tools.metal_available>`

This file follows the receipt shape of [BITNET_2B_DISPATCH_AND_STREAMING_RECEIPT_2026-11-26.md](./BITNET_2B_DISPATCH_AND_STREAMING_RECEIPT_2026-11-26.md). Copy measured cells from the JSON. Leave a cell blank rather than inventing a timing.

The frozen Xeon AVX2 comparison, **17.15 GFLOP/s INT8 versus 12.91 GFLOP/s packed ternary**, stays the historical CPU result. Filling this template **does not replace** those figures. It **does not authorize SCG-08 Gate 2**. Gate 2 remains **NO-GO** until a human signature exists, as recorded in [SCG08_GATE2_AUTHORIZATION_CRITERIA.md](../audits/2026-11-29-hold-reevaluation/SCG08_GATE2_AUTHORIZATION_CRITERIA.md). It does not execute or authorize [T81-AIOPT-001 M2](../../research/aiopt/T81-AIOPT-001-M2-ADVERSARIAL-DESIGN-ASSESSMENT.md); the 2026-11-29 disposition still blocks that milestone ([AIOPT_M2_DISPOSITION.md](../audits/2026-11-29-hold-reevaluation/AIOPT_M2_DISPOSITION.md)).

---

## 0. Commands the owner runs on the Apple M2 Mac

From the repository root, on branch `cursor/packed-ternary-device-probe`:

```bash
python3 examples/research/packed-ternary-devices/run_devices.py | tee build/packed-device-probe.json
python3 examples/research/packed-ternary-devices/stack_report.py | tee build/packed-device-stack.json
```

`stack_report.py` runs the probe again. Fill this template from `build/packed-device-stack.json`. The NPU model build uses Python 3.12 with `coremltools`. If that interpreter is not already on `PATH`, either export `T81_NPU_PYTHON` or let the script create `build/npu-venv` from Homebrew `python@3.12`. `clang++` must be able to link Metal and CoreML.

A nonzero exit means an executed lane missed the CPU oracle (`max_abs_error > 2e-2`), a lane was marked executed without a comparison, Metal was present but did not run, or a queried Core ML plan disagreed with the expectations below. Do not file those missing cells as passes.

---

## 1. CPU oracle comparison (`64×256`, tolerance `<= 2e-2`)

The oracle is the float64 logical-trit matvec in `cpu_oracle.py` (`cpu_oracle.kernel` is `float64_logical_trits`). Each device lane below is that lane's own output, not a copy of another lane.

| Lane | Executed | `matches_cpu_oracle` | `max_abs_error` | Notes from JSON |
| :--- | :--- | :--- | :--- | :--- |
| CPU int8 (`cpu`) | `<cpu.executed>` | `<cpu.matches_cpu_oracle>` | `<cpu.max_abs_error>` | `<cpu.backend>`; median µs `<cpu.int8_neon_median_us or null>` |
| Packed scalar (`packed_scalar`) | `<packed_scalar.executed>` | `<packed_scalar.matches_cpu_oracle>` | `<packed_scalar.max_abs_error>` | Portable 2-bit scalar. Not the NEON kernel. |
| NEON packed (`neon_packed`) | `<neon_packed.executed>` | `<neon_packed.matches_cpu_oracle>` | `<neon_packed.max_abs_error>` | Record `null` when this lane did not execute. |
| Metal GPU (`gpu`) | `<gpu.executed>` | `<gpu.matches_cpu_oracle>` | `<gpu.max_abs_error>` | `<gpu.measurement>`; median µs `<gpu.dispatch_wait_median_us or null>` |
| Neural Engine (`npu`) | `<npu.executed>` | `<npu.matches_cpu_oracle>` | `<npu.max_abs_error>` | `preferred_device=<npu.preferred_device>`; kernel `coreml_float16_matmul` when the slice ran |

`tools.metal_available` for this run: `<true, false, or null>`

---

## 2. Core ML planner assignments

These rows are the expectations the report checks. Copy `planner.statement`, `planner.checked`, and `planner.matches`. Do not treat an unchecked plan as an assignment.

| Shape | Batch | Expected device | Observed device |
| :--- | :---: | :--- | :--- |
| `64×256` | 1 | `cpu` | `<planner observed device, or "not checked">` |
| `1024×1024` | 1 | `cpu` | `<planner observed device, or "not checked">` |
| `4096×4096` | 16 | `neural_engine` | `<planner observed device, or "not checked">` |

`planner.checked`: `<true or false>`  
`planner.matches`: `<true, false, or null>`  
`planner.statement`: `<paste>`

The executed Neural Engine model, when it runs, is the `4096×4096` batch-16 float16 matmul. The `64×256` matvec occupies the leading slice. Its latency is that padded product, not the `64×256` kernel.

---

## 3. Preserved negative controls

- **Not a replacement measurement.** 17.15 GFLOP/s versus 12.91 GFLOP/s remains the frozen Xeon AVX2 INT8 versus packed-ternary result. No cell above restates those figures as an M2 result.
- **SCG-08 Gate 2 stays NO-GO.** This probe does not authorize a Gate 2 campaign, a latency distribution, or a hardware timing run under that gate.
- **T81-AIOPT-001 M2 stays EXECUTION_BLOCKED.** Candidate C is not authorized. This device probe is not that protocol and is not a preregistered Candidate C trial.
- **Skipped lanes stay skipped.** A missing Metal device, a missing NEON kernel, or a missing `coremltools` install is `executed: false`. It is not evidence that the lane matched the oracle.
- **Tiers 4 and 5 did not run.** Horizon D Plane 2 remains a design target. This receipt does not add executive reasoning or meta-cognition.
