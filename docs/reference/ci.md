---
layout: page
title: CI & Test Matrix
---

# T81 Foundation: CI & Test Matrix

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 Foundation: CI & Test Matrix](#t81-foundation-ci-&-test-matrix)
  - [1. Local Commands (Must-run before PR)](#1-local-commands-must-run-before-pr)
  - [2. GitHub Workflows](#2-github-workflows)
  - [3. Troubleshooting CI Failures](#3-troubleshooting-ci-failures)
  - [4. Required Checks Setup](#4-required-checks-setup)

<!-- T81-TOC:END -->


This doc explains how to reproduce the core CI workflows locally and which tests are run in GitHub Actions before merging. Paths are relative to the repository root.

Last reviewed: 2026-12-29 (`v4.0.0`).

______________________________________________________________________

## 1. Local Commands (Must-run before PR)

1. **Configure & build**
   ```bash
   cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
   cmake --build build --parallel
   ```
   - On memory-constrained hosts, build only the targets you changed: `cmake --build build --target t81 -j4`.
2. **Unit tests**
   ```bash
   ctest --test-dir build --output-on-failure
   ```
   - The suite executes the full CTest matrix declared in `CMakeLists.txt`. Use `ctest --test-dir build -R <regex>` for a targeted run.
   - Default language mode is C++23.
3. **C++20 compatibility lane**
   ```bash
   cmake -S . -B build-cxx20 -DCMAKE_BUILD_TYPE=Release -DT81_USE_CXX23=OFF
   cmake --build build-cxx20 --parallel
   ctest --test-dir build-cxx20 --output-on-failure
   ```
4. **Extended suite (optional but recommended for releases)**
   ```bash
   ctest --test-dir build -R "fuzz|property|axion" --schedule-random
   ```
5. **Docs**
   ```bash
   cmake --build build --target docs
   ```
   - Requires Doxygen. Regenerates `build/api/html` from `docs/reference/Doxyfile`; open `build/api/html/index.html` to inspect generated pages.
6. **Optional helpers**
   - `./build/t81 internal benchmark` to run the benchmark entrypoint (see `docs/reference/benchmarks.md`).
   - `cmake --build build --target t81` to recompile the CLI after changes.
   - `./build/t81 internal repro-hash tests/fixtures/t81lang_determinism` to run the T81Lang fixture reproducibility helper and print the current aggregate hash.
   - `python3 scripts/ci/t81lang_repro_gate.py --t81-bin build/t81 --fixtures-dir tests/fixtures/t81lang_determinism --workdir build/t81lang-repro --hash-out build/t81lang-repro/hash.txt --expected-hash-file tests/fixtures/t81lang_determinism/t81lang_repro_hash.txt` to run the authoritative T81Lang compile reproducibility gate locally.
   - `python3 scripts/ci/generate_repro_dashboard.py ...` to synthesize the reproducibility ledger report (see `docs/reference/REPRODUCIBILITY.md`).
   - `python3 scripts/ci/audit_workflow_actions.py --markdown-out build/workflow-action-audit.md` to snapshot workflow action pinning posture and migration candidates.
   - `python3 scripts/ci/audit_workflow_permissions.py --markdown-out build/workflow-permissions-audit.md` to snapshot workflow permissions posture and least-privilege drift.
   - `python3 scripts/ci/audit_workflow_actions.py --max-tagged 0 --max-unknown 0` to enforce CI pinning policy (no tag/unclassified `uses:` references).
   - `python3 scripts/ci/audit_workflow_permissions.py --max-missing 0` to enforce explicit permissions on all workflows.
   - `python3 scripts/ci/check_legacy_core_numeric_includes.py` to enforce the compatibility-shim policy (no new includes of `t81/core/{bigint,fraction}.hpp` outside allowlisted files).
   - `python3 scripts/ci/check_legacy_core_numeric_type_usage.py` to enforce the compatibility-shim policy (no new `core::BigInt` / `core::Fraction` type usage outside allowlisted files).
   - `python3 scripts/ci/check_legacy_v1_numeric_includes.py` to enforce consolidation policy (no new includes of migration-only `t81/core/{T81BigInt,T81Fraction}.hpp` outside allowlisted files).
   - `python3 scripts/ci/check_core_numeric_wrapper_thinness.py` to enforce thin-wrapper discipline in `runtime/isa/types/{bigint,fraction}.cpp` (no arithmetic implementation tokens in compatibility adapter files).
   - `python3 scripts/ci/check_v1_canonical_numeric_alias_usage.py` to enforce alias-based migration style in `tests/cpp/v1*_*.cpp` (use `t81::v1::CanonicalBigInt` / `t81::v1::CanonicalFraction`, avoid direct `t81::T81BigInt` / `t81::T81Fraction` there).
   - `scripts/ci/run_workflow_audits.sh` to run the governance audit bundle (workflow pinning, workflow permissions, and legacy numeric compatibility policy checks) in strict mode with one command.
   - `python3 scripts/ci/check_status_anchor_sync.py` to check that status docs match the current release version.
   - `python3 -m pytest tests/ci/test_status_anchor_sync.py tests/python/test_mcp_client.py` to run individual Python CI-script or SDK tests.

## 2. GitHub Workflows

All workflows live in `.github/workflows/`. "Path-filtered" means the workflow runs only when matching files change. Every pull request workflow cancels its older run when a newer commit arrives on the same PR.

| Workflow | Triggers | Key steps |
| --- | --- | --- |
| `ci.yml` | pushes/PRs on `main`, nightly, `workflow_dispatch` | Validates docs/spec structure, runs deterministic-profile enforcement, builds and tests on Linux, macOS, and Windows, runs the C++23/C++20 matrix, determinism and cross-arch gates, clang-tidy, sanitizers, TSan, and fuzzing, and reports `quality gate / required`. |
| `codeql.yml` | pushes/PRs + weekly | Runs CodeQL analysis for C/C++ (`Analyze (cpp)`). |
| `format.yml` | pushes + PRs | Checks `clang-format` on changed C++ files under `runtime/src/`, `include/`, `tests/`, and `examples/`. |
| `cross-platform-determinism.yml` | pushes/PRs + nightly + `workflow_dispatch` | Compares determinism results across platforms. |
| `rerun-unacquired-runner.yml` | `workflow_run` | Reruns failed jobs once for `ci.yml`, `cross-platform-determinism.yml`, `research-commons.yml`, and `python-wheels.yml` when an unacquired hosted runner is the only failure. |
| `runtime-contract.yml` | pushes/PRs + nightly + `workflow_dispatch` | Validates `spec/contracts/runtime-contract.json` against the `t81-vm` contract/tag/pin and requires explicit approval for marker drift. |
| `tla-verify.yml` | path-filtered pushes/PRs + `workflow_dispatch` | Runs the TLA+ model checks. |
| `research-commons.yml` | path-filtered PRs + `workflow_dispatch` | Checks Research Commons discovery contracts and the initiative's reconciliation with the hypothesis register on Python 3.9 and 3.13. |
| `checked-float-contract.yml` | path-filtered PRs + `workflow_dispatch` | Checks the draft checked float conversion reference. |
| `float-conversion-audit.yml` | path-filtered PRs + `workflow_dispatch` | Runs the native float conversion audit. |
| `ai-experiments-ci.yml` | path-filtered pushes/PRs + `workflow_dispatch` | Enforces the AI sandbox boundary, checks AI status doc freshness, and runs AI CLI smoke, TLOADHASH, VM trace, and phase-1 opcode checks. |
| `ai-kms-rotation.yml` | quarterly + `workflow_dispatch` | Rotates AI KMS keyrings and uploads the result. |
| `bench.yml` | path-filtered pushes + `workflow_dispatch` | Builds the shared benchmark runner, enforces the VM workload guardrail, and refreshes benchmark badge outputs. |
| `benchmark_packed_trit_vector.yml` | weekly + `workflow_dispatch` | Runs the packed-trit SIMD regression slice. |
| `avx2-membound-bench.yml` | `workflow_dispatch` | Runs native x86-64 AVX2 memory-bound benchmarks. |
| `inference-bench.yml` | weekly + release tags + `workflow_dispatch` | Regenerates the inference comparison benchmark report. |
| `repro-ledger.yml` | weekly + `workflow_dispatch` | Runs build/test, the T3_K reproducibility gate, Axion trace capture, and a benchmark snapshot, then publishes `reproducibility-ledger` artifacts. |
| `t81lang-repro-hash-refresh.yml` | `workflow_dispatch` | Regenerates `tests/fixtures/t81lang_determinism/t81lang_repro_hash.txt` and opens an automated PR. |
| `pre-commit-gate-demo.yml` | `workflow_dispatch` | Runs the pre-commit gate demo and verifies its handoff offline across architectures. |
| `qemu-boot.yml` | path-filtered pushes + `workflow_dispatch` | Captures an AArch64 QEMU boot. |
| `qemu-boot-x86.yml` | path-filtered pushes/PRs + `workflow_dispatch` | Builds `BOOTX64.EFI` and validates an OVMF boot. |
| `qemu-verification.yml` | path-filtered pushes/PRs + `workflow_dispatch` | Checks QEMU verification control flow and the AArch64 boot demo. |
| `documentation.yml` | path-filtered pushes + `workflow_dispatch` | Builds PDFs, injects TOCs, and regenerates the sidebar and search index. |
| `python-wheels.yml` | tags + path-filtered PRs + `workflow_dispatch` | Builds Python SDK wheels and tests each one, including the external consumer template. |
| `docker.yml` | tags + path-filtered PRs + `workflow_dispatch` | Builds and smoke-tests the container image, then pushes it on release tags. |
| `release.yml` | tags + `workflow_dispatch` | Builds and publishes release assets (see `docs/process/roadmaps-plans/RELEASING.md`). |

## 3. Troubleshooting CI Failures

- **Build errors:** rerun `cmake --build build --verbose` and inspect the compiler output for missing includes or changed flags.
- **Test failures:** run `ctest --test-dir build -R <test-name> -V`, or run the failing binary directly from `build/`.
- **CodeQL / static issues:** check GitHub comments for file references; run `codeql` locally if needed (install via GitHub CLI).
- **Stale AI status docs:** `AI Experiments CI` fails when a tracked status doc is past its 30-day window and the change touches `research/experimental/ai/`. Other changes only warn. Review the doc and update its `Last Updated:` line.
- **Hosted runner not acquired:** a macOS arm64 job can be `cancelled` before any step runs when GitHub never assigns a hosted runner. The job record then has an empty `runner_name`, `runner_id` 0, no steps, and the annotation "The job was not acquired by Runner of type hosted even after multiple attempts". In `ci.yml`, `needs.build-and-test.result` is `abandoned` and `quality gate / required` fails and names each unsuccessful job. `.github/workflows/rerun-unacquired-runner.yml` reruns the failed jobs once for `ci.yml`, `cross-platform-determinism.yml`, `research-commons.yml`, and `python-wheels.yml` when this is the only failure and no newer pull request run exists. If the rerun misses again, re-run the workflow manually. `abandoned` never counts as success.
- **Markdown link warnings:** the exact Investigation 10A citations listed in `scripts/ci/lychee_link_check.py` produce a warning when they are still rate-limited or timing out after three crawls. The IBM research URL is checked by `scripts/ci/check_ibm_publication_link.py`, which warns on a CloudFront/WAF block or an exhausted transient error only while Crossref still resolves the cited DOI. HTTP 404 and missing local files still fail. The job summary lists every link error seen across attempts.

## 4. Required Checks Setup

Branch protection cannot be declared from repository source. Configure it in
GitHub settings and mark these checks as required:

- `quality gate / required`
- `Analyze (cpp)`

`quality gate / required` aggregates the required `ci.yml` jobs, including the
cross-arch bit-identity gates and sanitizers. See `docs/status/CI_GATE_STATUS.md`
for the current gate inventory.
