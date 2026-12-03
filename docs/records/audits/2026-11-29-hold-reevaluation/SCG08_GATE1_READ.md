# SCG-08 Gate 1 read, 2026-11-29

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [SCG-08 Gate 1 read, 2026-11-29](#scg-08-gate-1-read-2026-11-29)
  - [What ran](#what-ran)
  - [Source boundaries that this read confirms](#source-boundaries-that-this-read-confirms)
  - [What this does not do](#what-this-does-not-do)

<!-- T81-TOC:END -->


**Label: AI-assisted local read. Not an independent review. Not formal Gate 1 acceptance.**

Checked against `experiments/scg08_arithmetic_work/` at `8c49c6b867db74aaec6d438cf8817b3070c6a8e0`. The earlier packet `docs/records/audits/2026-11-23-scg08-gate1-reproduction/` remains the Linux GCC reproduction. This read does not replace it and does not authorize Gate 2.

## What ran

Standalone smoke binary, schema validation of the committed evidence file, and the validator's negative suite. Exact commands are in [commands.txt](commands.txt).

| Check | Result |
|---|---|
| Standalone `t81_exp_scg08_01` smoke | Exit 0. Printed `Cumulative Trials: 179 / 1000` and `Gate 2 Status: STRICTLY WITHHELD`. |
| Positive schema validation | Exit 0. Sentence: `passes supported schema checks and domain rules for t81.scg08.carry-experiment.v1`. |
| Negative schema suite | Exit 0. 94 cases rejected. Draft 7 parity then ran with `jsonschema==4.26.0`: 61 rejection cases and 2 positive records passed. |
| CTest `^t81_exp_scg08_01` | **NOT RUN.** |
| Registered `--negative` subprocesses | **NOT RUN.** The parent smoke says those checks are registered separately in CTest. |
| Gate 2 campaign | **NOT RUN.** |

`TrialBudgetEnforcer::GATE1_MAX_CUMULATIVE_TRIALS` is `1000` in `tier2_work_harness.hpp`. `record_trial()` increments, then exits 1 when the count passes 1000. The parent process stopped at 179.

## Source boundaries that this read confirms

- `main()` prints the withheld line after the smoke functions return. There is no campaign path in that function.
- `spec/rfcs/RFC-00E1-balanced-ternary-multi-precision-arithmetic-contract.md` is still `draft`, and its Gate 2 line is still `STRICTLY WITHHELD / STRICT NO-GO`.
- `GATE1_IMPLEMENTATION_REPORT.md` section 10 still says formal Gate 1 acceptance is withheld and Gate 2 is strict no-go.
- The Phase 0 charter still says Gate 1 status **NOT GRANTED** and still names `tests/cpp/test_scg08_01_carry_work.cpp`. That path is absent. The harness that ran lives at `experiments/scg08_arithmetic_work/test_exp_scg08_01.cpp`. The charter text was not edited.
- `gate1_evidence_record.json` still stores the historical Tier 1 figures `f_occ` 0.290000 and 0.470000, `f_gen_given_0` 0.243243 and 0.272727, `mean_run_length` 1.611111 and 3.133333. This smoke printed different Tier 1 figures: ternary `f_gen|0` 0.1875, `f_occ` 0.2, mean run 1.33333; binary `f_gen|0` 0.326923, `f_occ` 0.51, mean run 3. Those match the fresh macOS figures already recorded in report section 9. The historical JSON was not rewritten. No comparative claim is drawn from either set.
- `evidence_generation_sha` remains unverified in the report. This read did not authenticate it.

## What this does not do

Passing the smoke binary does not accept Gate 1. The roadmap's completion condition for an independent review is still open, because this author is the same session that recommended the read and CTest was not run. Draft 7 parity did run afterward, in a temporary virtualenv, and it passed. Gate 2 stays **STRICT NO-GO**.
