# Ternary Substrate Conformance Kit (v0.1.0, experimental)

Status: experimental research instrument, not normative. Correctness only.

This kit is a portable yardstick for balanced-ternary implementations. RFC-0055 requires a "conformance corpus proving semantic equivalence" before any native ternary target (emulator, FPGA or chip) can be called a T81 target. The existing `spec/conformance/*.t81` programs only run on T81VM, so no implementation outside the VM had anything to be checked against. This kit supplies that corpus for the arithmetic and packed-encoding layer.

Passing the corpus says nothing about speed, energy, area or any advantage of ternary representation. CPU ternary kernel optimization remains frozen (`docs/research/TERNARY_RESEARCH_CLOSURE_AND_NEXT_HYPOTHESIS.md`), and hardware-advantage questions (H01, H05) remain blocked on external device evidence.

## What is in it

| File | Role |
| :--- | :--- |
| `oracle.py` | Generates `corpus.v1.json` from Python arbitrary-precision integers. Never runs trit arithmetic. |
| `corpus.v1.json` | 4388 vectors across 14 operations and 5 fault classes, pinned by `vectors_sha3_512`. |
| `trit_machine.py` | Independent trit-level model. All arithmetic goes through the tisc-spec 5.2.1 full-adder and trit-product tables; operands are never converted to integers. |
| `run_kit.py` | Runs the corpus against a Python target and emits a `t81.substrate-kit-result.v1` record. |
| `cpp/substrate_kit_runner.cpp` | Checks T81's C++ surfaces: scalar `t81::ternary::add`, `T81BigInt`, `T81Int<3/9/27>`, `ComputeTritVector`. |
| `profiles/trit_machine_model.profile.json` | RFC-0055 target profile for the model, validated against `spec/rfcs/RFC-0055-hardware-target-profile-schema.json`. |
| `discrepancies/` | Research Commons discrepancy records for findings the kit surfaced. |
| `test_substrate_kit.py` | Drift, independence, schema and mutation tests. |

Operations and their sources (`op_sources` in the corpus): `neg`, `abs`, `sign`, `normalize`, `add`, `sub`, `mul`, `cmp` (RFC-0049); `div_trunc`, `mod_trunc`, `add_fixed`, `mul_fixed` (tisc-spec 5.2.1); `pack`, `unpack` (RFC-0044, tisc-spec 5.2.2).

## Run it

```bash
python3 research/experiments/ternary_substrate_kit/run_kit.py
python3 research/experiments/ternary_substrate_kit/test_substrate_kit.py

cmake --build build --target t81_substrate_kit_runner -j4
ctest --test-dir build -R t81_substrate_kit --output-on-failure
```

## Results at v0.1.0 (local, macOS arm64)

First recorded 2026-12-18. Re-run 2026-12-28 on `cc82b445a` after a Release configure of `t81_substrate_kit_runner`:

- Trit-level model: 4388 of 4388 vectors pass.
- C++ surfaces: scalar 660, `T81BigInt` 2646, `T81Int<N>` 840 and packed 242 checks; all pass. `div_trunc`/`mod_trunc` are not bound in C++: `T81BigInt::div_mod` is Euclidean by design, and the VM's DIV/MOD opcodes compose truncation on top of it (`runtime/vm/vm.cpp`).
- Mutation testing: ten deliberately broken models must each fail at least one vector (dropped carry, flipped carry, wrong trit product, broken negation, floor instead of truncating division, off-by-one overflow, sign read before normalizing, forbidden packed pattern emitted or accepted, tail bits ignored). All ten are caught. The "sign read before normalizing" mutant initially survived, which exposed a corpus gap that was closed by adding padded-input `sign`, `neg` and `abs` vectors.
- Discrepancy found: `T81BigInt::str()` and `t81::lang::format_canonical` render negative values as sign-plus-magnitude, not canonical balanced ternary (for example −2 renders as `-+-`, which read as canonical balanced ternary is −7). The 2026-12-28 re-run again reported 691 of 1816 correct `T81BigInt` results as non-canonical, all of them negative. The arithmetic is correct. Both files sit in the frozen `include/t81/**` surface and were left unchanged; see `discrepancies/bigint_str_sign_magnitude.json`. On 2026-12-29 option (b) was adopted: `runtime/src/core/canonical_bigint_str.hpp` renders canonical balanced ternary outside the frozen surface, and the runner's `bigint_canonical_str` check matched all 1816 results on macOS arm64.

These are self-authored tests of self-authored code. They establish that the corpus is internally consistent and that it detects the listed faults. They are not independent validation.

## Adding a target

A target passes the kit when it reproduces every vector's `expect` exactly: `{"value": ...}` or `{"fault": <class>}`. Python targets implement the operations in `trit_machine.execute`; others can consume the flat view from `oracle.py --tsv-out FILE` (columns are listed in `oracle.TSV_COLUMNS`). A non-VM target should also submit an RFC-0055 profile and record anything unsupported in `unsupported_tisc_features` rather than skipping vectors silently.

## Limits and open questions

- Coverage is the arithmetic and packed-encoding layer only: no TISC programs, floating point, fractions, tensors, Axion, CanonFS or trace semantics.
- Precedence between simultaneous faults (for example a wrong length plus a forbidden pattern) is unspecified upstream, so every fault vector violates exactly one rule.
- Fixed-width coverage uses widths 3, 9 and 27; `T81Int<N>` behaviour above 40 trits (where `to_int64` is limited) is not exercised.
- Regenerating the corpus changes `vectors_sha3_512`; the digest establishes content identity only.
