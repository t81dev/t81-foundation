# Structural integrity and verified-surface rerun for v2.3.1

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Structural integrity and verified-surface rerun for v2.3.1](#structural-integrity-and-verified-surface-rerun-for-v231)
  - [Checklist paths that are not in the tree](#checklist-paths-that-are-not-in-the-tree)
  - [Dependency firewall (re-run)](#dependency-firewall-re-run)
  - [Legacy path script (re-run, not a clean confirmation)](#legacy-path-script-re-run-not-a-clean-confirmation)
  - [Configure and targeted build (re-run)](#configure-and-targeted-build-re-run)
  - [Verified-surface tests that were executed](#verified-surface-tests-that-were-executed)
  - [What this rerun does not do](#what-this-rerun-does-not-do)

<!-- T81-TOC:END -->


Status: Partial rerun. The 2026-02-25 audits were not redated.
Evidence base: `e41e98c0de5bf307e2a64f95d218c1fc847ccd64`
Run: 2026-11-30T19:26:37Z

## Checklist paths that are not in the tree

`docs/product/RELEASE_DISCIPLINE.md` and
`docs/records/status-history/RELEASE_DISCIPLINE_CHECKLIST.md` name:

| Checklist path | This tree |
| :--- | :--- |
| `docs/status/STRUCTURAL_INTEGRITY_REPORT.md` | absent |
| `docs/status/VERIFIED_SURFACE_AUDIT.md` | absent |
| `docs/status/DETERMINISTIC_CORPUS_MANIFEST.md` | absent |
| `docs/status/GOVERNED_AGI_PROMOTION_PIPELINE.md` | absent |
| `docs/status/RELEASE_DISCIPLINE_CHECKLIST.md` | absent |

The files that do exist, and their dates as written in those files:

| Path | Date in the file |
| :--- | :--- |
| `docs/records/audits/STRUCTURAL_INTEGRITY_REPORT.md` | 2026-02-25 |
| `docs/records/audits/VERIFIED_SURFACE_AUDIT.md` | 2026-02-25 |
| `docs/records/audits/DETERMINISTIC_CORPUS_MANIFEST.md` | 2026-02-25 |
| `docs/records/status-history/GOVERNED_AGI_PROMOTION_PIPELINE.md` | not revalidated |

Those dates were not copied forward. The February structural report says
`ctest` passed `247/247` and that the dependency firewall had 1 waiver at
`core/vm/vm.cpp:24`. This rerun did not reproduce that ctest count, and the
waiver file now has no waiver rows.

## Dependency firewall (re-run)

Command: `python3 scripts/architecture/check_dependency_firewall.py`
Exit: 0

```
Dependency firewall check
Scanned roots: core, kernel, runtime, experimental, tooling, tools, include/t81, internal
Waivers loaded: 0
No unwaived dependency firewall violations found.
```

`scripts/architecture/dependency_firewall_waivers.tsv` is a header comment
only (1 line). `iter_files` skips a root that is not a directory. Present
scan roots: `kernel`, `experimental`, `tools`, `include/t81`. Absent, so
not scanned: `core`, `runtime`, `tooling`, `internal`. The pass is "no
unwaived violation in the roots that exist," not a scan of `core/`.

## Legacy path script (re-run, not a clean confirmation)

Command: `bash scripts/architecture/check_legacy_paths.sh`
Exit: 0. Last stdout line: `legacy path scan: PASSED`.

Stderr repeated, once per pattern: `rg` could not open `core`, `runtime`,
`tooling`, and `pdf` (`No such file or directory`). `rg` then exits 2.
The script treats any non-zero `rg` status as `[ok] no matches`, including
exit 2, even when stdout already printed hits. Stdout contains
`include/t81/core` and `src/vm` mentions in notebooks, book translations,
and research records, and the script still printed `[ok]` for those
patterns. This exit 0 is not evidence that deprecated paths are absent.
The 2026-02-25 PASS line is not re-established.

## Configure and targeted build (re-run)

First configure, default `c++` (LLVM clang 18 via `/usr/bin/c++`), failed
while detecting the compiler ABI:

```
/usr/bin/ld: cannot find -lstdc++: No such file or directory
CONFIGURE_EXIT:1
```

`g++` (GCC 13.3.0) links. Second configure exited 0:

```
cmake -S . -B /tmp/t81-v231-build -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER=gcc -DCMAKE_CXX_COMPILER=g++ \
  -DT81_BUILD_TUI=OFF -DT81_BUILD_BENCHMARKS=OFF \
  -DT81_BUILD_EXAMPLES=OFF -DT81_BUILD_FUZZ_TESTS=OFF \
  -DT81_BUILD_TESTS=ON -DT81_ENABLE_LLAMA_CPP=OFF
```

CMake printed `Configuring done (5.1s)` and a warning that QEMU/EFI guest
targets are disabled because Homebrew clang was not found. That warning is
from `ternaryos/CMakeLists.txt`. Doxygen was not found.

`cmake --build /tmp/t81-v231-build --target t81 e2e_ast_ir_canonical_determinism_test e2e_compile_determinism_test t81_vm_determinism_property_test t81_isa_binary_io_determinism_test -j4`
exited 0.

Not run locally: full `cmake --build` of every target, and full `ctest`.
The February report's `247/247` is not a result of this rerun.

## Verified-surface tests that were executed

| Command | Exit | Stdout |
| :--- | :--- | :--- |
| `t81lang_repro_gate.py` with `--expected-hash-file tests/fixtures/t81lang_determinism/t81lang_repro_hash.txt` | 0 | `T81Lang gates passed: fixtures=21 hash=ea52b9edf85a7392f2fb49814253d4f2972a79ee205a8be8246f1c40356dff71` |
| `e2e_ast_ir_canonical_determinism_test` | 0 | `e2e ast/ir canonical determinism test passed!` |
| `e2e_compile_determinism_test` | 0 | `e2e compile determinism test passed!` |
| `t3k_repro_gate.py` | 0 | `T3_K gates passed: sha256=c8ee8a402c8d0cc10a2a9f559a729856266c443ce9e93f40a512a93243889e0e` |
| `t81_vm_determinism_property_test` | 0 | empty |
| `t81_isa_binary_io_determinism_test` | 0 | `tisc binary io determinism test passed!` |
| `/tmp/t81-v231-build/t81 --version` | 0 | `T81 Foundation 2.3.1` |

SHA-256 of the reference files themselves (file bytes, not the digests stored
inside them):

```
f888ea96f0fa4a8bd296a0ebd86db22a6ce8460662fde19b9bfb326d78d97b3e  tests/fixtures/t81lang_determinism/t81lang_repro_hash.txt
7e664acc84ac605f76d024b65062e11b2278fc7e5cdd7d4d30dffb6794969821  tests/fixtures/t81lang_determinism/t81lang_ast_ir_repro_hash.txt
```

The AST/IR test does not print its computed SHA3-512 when it matches. The
match is the process exit. The expected file's text is
`c569323ddf2ec5cfe923597d5b365f85d479955fc81db3f2210fc13658cccd8f19085233517d8e9833ded1f973febd3c72ed91c9d0ee58e1a777852612d385f7`.

Not executed, so not claimed: `test_T81Float_rounding`, `test_T81Float.cpp`,
tritwise backend equivalence, `vm_trace_test`, and any second architecture.
`tests/cpp/test_T81Float_arithmetic.cpp`, cited by the registry and by the
2026-02-25 audit, is not in the tree.

## What this rerun does not do

It does not replace `docs/records/audits/STRUCTURAL_INTEGRITY_REPORT.md` or
`docs/records/audits/VERIFIED_SURFACE_AUDIT.md`, and it does not create the
missing `docs/status/` copies. A later full audit would need a complete
`ctest` on a toolchain that can link, plus the float and trace tests the
registry names, on more than one architecture.
