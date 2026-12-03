# Determinism Surface Registry review for v2.3.1

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Determinism Surface Registry review for v2.3.1](#determinism-surface-registry-review-for-v231)
  - [Registry rows as read](#registry-rows-as-read)
  - [Surfaces touched since `v2.3.0`](#surfaces-touched-since-`v230`)
    - [DCP-certified (registry Verified, and the diff touches the implementation)](#dcp-certified-registry-verified-and-the-diff-touches-the-implementation)
    - [Governed non-DCP](#governed-non-dcp)
    - [Experimental (ambiguity default from `docs/product/RELEASE_DISCIPLINE.md` §3A)](#experimental-ambiguity-default-from-`docsproductrelease_disciplinemd`-§3a)
  - [Citation gaps found while reading the registry](#citation-gaps-found-while-reading-the-registry)
  - [Hashes produced on this host](#hashes-produced-on-this-host)
  - [CI on the evidence SHA (not a local cross-arch run)](#ci-on-the-evidence-sha-not-a-local-cross-arch-run)

<!-- T81-TOC:END -->


Status: Review recorded. Registry file not edited.
Evidence base: `e41e98c0de5bf307e2a64f95d218c1fc847ccd64`
Reviewed: 2026-11-30T19:26:37Z
Registry: `docs/governance/DETERMINISM_SURFACE_REGISTRY.md` (read, not modified)

Claims below are bounded by that registry. This review does not promote a
surface and does not mark a release GO.

## Registry rows as read

Section 3 of the registry, at this SHA:

| Surface | Status in the registry |
| :--- | :--- |
| TISC Opcode Semantics | Verified |
| VM Interpreter Execution | Verified |
| Data Type Canonical Encoding | Verified |
| Soft-Float Deterministic Math | Verified |
| Compiler Bytecode Emission | Partial |
| T3K Quantization | Verified |

Section 4 still lists real-time scheduling, network IO, hardware FPU, and
performance timing as outside the guarantee, and lists JIT, Axion epoch
runtime, and accelerator paths as experimental or governed non-DCP.

## Surfaces touched since `v2.3.0`

`git diff --name-only v2.3.0..e41e98c0` (tag `v2.3.0` =
`be816e2123dc2a22ee31339eb6b5f27a1bc60c8b`).

### DCP-certified (registry Verified, and the diff touches the implementation)

VM Interpreter Execution:

- `vm/vm.cpp` and `vm/policy_trace_bridge.cpp` (`b5cbbc99`, `#907`).
- On the default allow-all engine with no loaded policy, `eval_axion_call`
  returns `Allow` / `"Default policy: allow all"` without calling
  `axion_engine_->evaluate`. `make_syscall_context` copies `trace_reasons`
  only when the loaded policy has loops, match guards, segment requirements,
  Axion event requirements, alignment requirements, or bytecode.
- JIT enter/exit reason strings are built with `std::to_chars` into a
  128-byte stack buffer instead of `std::ostringstream`. The words
  (`pc=`, `trace-len=`, `executed=`, `exit-kind=`, `completed`, `branch`,
  `guard-deopt`, `policy-deny`, `axion-boundary`) are the same literals.
- Local `t81_vm_determinism_property_test` exited 0 and printed nothing.
  `vm_trace_test` was not built or run in this review. Cross-architecture
  replay was not executed on this host (x86_64 only).

Public API lock, version macros only:

- `include/t81/config.hpp` patch field only, plus the matching
  `PUBLIC_API_LOCK.json` version and digest. No other `include/t81/**/*.hpp`
  hunk in the range. SemVer check passed (digest
  `3258c72a23445b7d80729d8e2e3cf9b50e3ab6812fb050a12f936284fd9aa888`).

TISC opcode semantics: `spec/tisc-spec.md` is not in the diff.
`check_tisc_freeze_integrity.py` exited 0 (`209` opcodes, reserved range
clean). That script's success line says `TISC v1.1.0`. This review does not
edit the opcode registry or the ISA spec.

Data-type canonical encoding: `t81_isa_binary_io_determinism_test` exited 0
and printed `tisc binary io determinism test passed!`. No `isa/types` hunk
is in the diff.

Compiler bytecode emission stays **Partial** in the registry. Local gates
matched the checked-in hashes (see the packet). That match does not move
the row from Partial to Verified.

### Governed non-DCP

No touched surface is classified governed non-DCP in this review.
`docs/status/GOVERNED_AGI_PROMOTION_PIPELINE.md` is not in the tree. The
historical copy `docs/records/status-history/GOVERNED_AGI_PROMOTION_PIPELINE.md`
was not used as a promotion-gate revalidation.

### Experimental (ambiguity default from `docs/product/RELEASE_DISCIPLINE.md` §3A)

- `fs/canonfs_interchange_ops.cpp` (`#912`). Import of a symlink uses
  `lexically_relative`; a symlink input is not classified as a directory and
  is not reported as a missing source via `fs::exists`; an empty evaluator
  reason becomes `"denied by policy evaluator"` when the verdict is not
  allowed. Draft RFC-00D1. Not a registry Verified row.
- `tools/cli/ai/ai_cli_shared.cpp` (`#914`). `classify-fixed` provenance JSON
  gains `source_sha3_512` when that digest is non-empty. AI CLI path, not a
  registry Verified row.
- Wheel packaging (`#913`): `pyproject.toml` `2.3.1`,
  `ffi/python/t81/examples/stranger_proof.py`, console script
  `t81-stranger-proof`. Packages the `#905` example. Not a DCP surface.
- Example and research artifacts, not interpreter surfaces:
  `examples/agent-handoff/`, `examples/stranger-proof/README.md`,
  `benchmarks/h07_wasmtime_opa/`, `docs/research/H07_WASMTIME_OPA_COMPARISON.md`,
  `docs/rfcs/RFC-00D4-agent-receipt-handoff.md`.

`experimental/` has no file in the diff. `src/vm/CMakeLists.txt` only adds
`${CMAKE_DL_LIBS}` to `t81_vm`. That is a link line, not a registry row.

## Citation gaps found while reading the registry

These are documentation mismatches. No determinism mismatch was produced by
the gates that ran. They are not recorded here as Severity 2 or 3 incidents.

1. Registry §3 cites `tests/cpp/test_T81Float_arithmetic.cpp`. That path is
   absent. Present float tests include `tests/cpp/test_T81Float.cpp`,
   `tests/cpp/test_T81Float_rounding.cpp`, `tests/cpp/test_T81Float_clamp.cpp`,
   `tests/cpp/test_t81float_soft_math.cpp`. None of those were executed in
   this review.
2. `docs/records/audits/VERIFIED_SURFACE_AUDIT.md` (Last Updated 2026-02-25)
   cites `core/vm/`, `core/isa/`, `core/types/`, `lang/stdlib/`, and
   `src/codec/`. At this SHA, `core/`, `src/codec/`, and `lang/stdlib/` are
   absent. Interpreter sources live under `vm/`. The audit file's date was
   not changed. See the rerun note.

## Hashes produced on this host

| Gate | Result |
| :--- | :--- |
| `t81lang_repro_gate.py` | exit 0, `fixtures=21`, hash `ea52b9edf85a7392f2fb49814253d4f2972a79ee205a8be8246f1c40356dff71`, equal to `tests/fixtures/t81lang_determinism/t81lang_repro_hash.txt` |
| `e2e_ast_ir_canonical_determinism_test` | exit 0, `e2e ast/ir canonical determinism test passed!` The test compares its SHA3-512 aggregate to `t81lang_ast_ir_repro_hash.txt` and does not print the digest on success. File contents: `c569323ddf2ec5cfe923597d5b365f85d479955fc81db3f2210fc13658cccd8f19085233517d8e9833ded1f973febd3c72ed91c9d0ee58e1a777852612d385f7` |
| `e2e_compile_determinism_test` | exit 0, `e2e compile determinism test passed!` |
| `t3k_repro_gate.py` | exit 0, round-trip payload match, sha256 `c8ee8a402c8d0cc10a2a9f559a729856266c443ce9e93f40a512a93243889e0e`. The script has no checked-in expected hash; this value is the hash it wrote. |
| `t81_isa_binary_io_determinism_test` | exit 0, `tisc binary io determinism test passed!` |
| `t81_vm_determinism_property_test` | exit 0, empty stdout |

Fixture directory listing at this SHA is 21 `*.t81` files (the 16 numbered
programs in the 2026-02-25 corpus manifest, plus `test_bigint_truncation.t81`,
`test_invalid_base81.t81`, `test_invalid_chars.t81`, `test_invalid_digit.t81`,
`test_small_bigint.t81`). The gate hashed all 21 and matched the committed
bytecode hash. `docs/status/DETERMINISTIC_CORPUS_MANIFEST.md` does not exist.
`docs/records/audits/DETERMINISTIC_CORPUS_MANIFEST.md` is still dated
2026-02-25 and still lists 16 programs. That file was not redated.

## CI on the evidence SHA (not a local cross-arch run)

Check runs for `e41e98c0de5bf307e2a64f95d218c1fc847ccd64`: 42 success,
1 failure, 4 skipped, 1 cancelled (48 total).

Successes that the registry names as CI enforcement included
`gate / t81lang cross-arch bit-identity`, `gate / t3k cross-arch bit-identity`,
`gate / determinism slice / linux-x86_64 / clang`,
`gate / tritwise-determinism / no-simd`,
`gate / tritwise-determinism / avx2-asan`,
`gate / determinism repeatability / linux-x86_64 / clang`, and
`determinism / linux-x86_64`.

`determinism / macos-arm64` was `cancelled` (job `142034119585` on run
`46471461833`; the job API returned an empty `steps` array).
`determinism / cross-platform compare` was `skipped`. This host did not
repeat that compare.

The failure is `ledger / reproducibility dashboard` (scheduled run
`46482889028`). CTest stopped before that workflow's `t81lang_repro_gate.py`
and `t3k_repro_gate.py` steps. Detail is in the incident check.
