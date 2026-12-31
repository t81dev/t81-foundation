# T81 Status Review — `v4.0.0` Maintenance and PR `#993` (2026-12-29)

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 Status Review — `v4.0.0` Maintenance and PR `#993` (2026-12-29)](#t81-status-review-—-`v400`-maintenance-and-pr-`#993`-2026-12-29)
  - [1. Overall](#1-overall)
  - [2. CI on `main`](#2-ci-on-`main`)
  - [3. PR `#993`](#3-pr-`#993`)
  - [4. Open PR Queue](#4-open-pr-queue)
  - [5. Research Position](#5-research-position)
  - [6. Remaining Gaps](#6-remaining-gaps)
  - [7. Next Gate](#7-next-gate)

<!-- T81-TOC:END -->


**Status:** Non-normative dated operational snapshot. It grants no merge, release, hold lift, RFC acceptance, or experiment authority.
**Pinned `origin/main`:** `cc82b445a79205521954dd8f4c029f7ceedb53dc` (`#988`, 2026-12-22 ET)
**Pinned branch:** `fix/substrate-ci-kit-continuity` at `c191072f9bf74bf74e47544d48bfaa56de4c97d3` (PR [`#993`](https://github.com/t81dev/t81-foundation/pull/993), open)
**Release:** tag `v4.0.0` at `d9d27885`; PyPI serves `t81==4.0.0`; `PUBLIC_API_LOCK.json`, `SUBSTRATE_CONTRACTS.json`, and `pyproject.toml` are `4.0.0`; `TISC v1.9.0` (209 opcodes) is frozen.

---

## 1. Overall

T81 is in `v4.0.0` substrate maintenance. The released runtime, airlock, CanonFS, receipt, and Python SDK surfaces are stable at `4.0.0`. The main operational problem is red scheduled CI on `main`, caused by external citation outages and missed macOS runners. PR `#993` carries the repairs and a repository-wide refresh, and its hosted CI was still running when this snapshot was taken.

## 2. CI on `main`

| Workflow | Latest run | Result |
| :--- | :--- | :--- |
| T81 Foundation CI | [52501466236](https://github.com/t81dev/t81-foundation/actions/runs/52501466236) (2026-12-29) | Failed: `lint / spec & docs` hit HTTP 403 on an IBM citation. The 2026-12-27 and 2026-12-28 runs also failed on citation outages. |
| Cross-Platform Determinism Verification | [52528265941](https://github.com/t81dev/t81-foundation/actions/runs/52528265941) (2026-12-29) | Failed: `determinism / macos-arm64` was cancelled, so the cross-platform comparison was skipped. |
| runtime-contract | [52522503417](https://github.com/t81dev/t81-foundation/actions/runs/52522503417) (2026-12-29) | Passed |
| Reproducibility Ledger | [52326693190](https://github.com/t81dev/t81-foundation/actions/runs/52326693190) (2026-12-28) | Passed |
| CodeQL | [52225496111](https://github.com/t81dev/t81-foundation/actions/runs/52225496111) (2026-12-28) | Passed |

## 3. PR `#993`

PR `#993` contains:

- CI repairs: FTXUI archive retry, bounded warnings for Investigation 10A citation outages, a WAF-aware IBM publication check, and one automatic rerun after a missed hosted runner.
- The experimental [ternary substrate conformance kit](../../../research/experiments/ternary_substrate_kit/README.md) and the [ARCH-003 external evidence watch](../../research/continuity/ARCH003_EXTERNAL_EVIDENCE_WATCH.md).
- Commit `c191072f9`: the Linux build fix for the kit runner, remapped CI checks and build paths, refreshed architecture, governance, and user docs, the dependency firewall fixes, new governance classifications, the H07 resync, the `stranger_proof` install message, the canonical BigInt renderer, and the reworked AI Experiments CI.

The previous head `2f25bdace` failed to build on Linux because `substrate_kit_runner.cpp` made an ambiguous `T81Int(long long int)` call. `c191072f9` casts those arguments to `std::int64_t`.

At about 10:00 ET on 2026-12-29, 19 checks on `c191072f9` had passed, 22 were pending, and one informational check had failed. Passed checks included `lint / spec & docs`, `product / dcp integrity`, Format Check, runtime-contract, TLA+ formal verification, and the reworked [AI Experiments CI run 52545310021](https://github.com/t81dev/t81-foundation/actions/runs/52545310021). The build matrix, CodeQL, determinism, and Python Wheels were still running.

The failed check is the informational `architecture / invariants (informational)` job. `scripts/architecture/check_legacy_paths.sh` now reports a missing `rg` as an error, and the runner does not have ripgrep installed. Before `c191072f9` that missing tool was silently treated as a pass.

## 4. Open PR Queue

| PR | Subject | Observed state |
| :--- | :--- | :--- |
| `#993` | CI repairs, substrate kit, repository refresh | Open; hosted CI in progress |
| `#992` | WAF-aware IBM publication link check | Draft; checks passing; adapted into `#993` |
| `#991` | FTXUI archive download retry | Open; equivalent fix is in `#993` |
| `#986` | Record of a macOS arm64 runner miss | Draft; checks passing |
| `#983` | SDK discrete math, Plane 2 scaffold, agent golden loop | Open; 31 files, about 5,200 added lines; `lint / spec & docs` failed on the IBM 403 |
| `#956` | Docker image path fixes | Draft; lint failed on the IBM 403; its remaining fixes were folded into `#993` |
| `#987`, `#990`, `#994` | Dependabot GitHub Actions updates | `#990` passing; `#987` and `#994` failed lint on the IBM 403 |

The only open issue is `#555`, a research inquiry on Dual-Rail bitplanes and carry-save `POPCNT`.

## 5. Research Position

| Hypothesis | Current position |
| :--- | :--- |
| H01 | Physical evaluation blocked pending matched three-state device data |
| H02 | Historical Hanoi routines rejected; `SCG-08` Option A closed (`H02-A` supported, software limb work falsified); Option B unauthorized |
| H03 | Four-trit grouping established mathematically; no grouping-specific performance advantage |
| H04 | Original H04 under-specified; H04-R02 reports a conditional negative model result |
| H05 | Abstention-cost protocol is a draft with execution unauthorized; ARCH-003 remains `HOST_CLOCK_ENFORCEMENT_BLOCKED` |
| H06 | No independently reproduced inference or energy advantage |
| H07 | Closed as `PARTIALLY SUPPORTED (REGIME-BOUNDED)`; Protocol 001 remains `NOT READY` |
| H08 | No controlled study of AI productivity |

Retired or parked holds are unchanged: `F01` M1–M6 `STOP`, `T81-AIOPT-001` M2 `EXECUTION_BLOCKED`, `AXION-AI-001` archived and inactive, and `DEC-004` Horizon D planned-only.

## 6. Remaining Gaps

- CI-04 (Windows and ARM64 portability) is the only open hardening item, targeted for 2027-01-31.
- The frozen `T81BigInt::str()` still renders negative values as sign-magnitude. `runtime/src/core/canonical_bigint_str.hpp` provides the canonical form for internal callers.
- The signed multi-lane AI evidence pipeline is retired. Restoring it needs a current AI CLI adapter, a provisioned model fixture, and rotated signing keys.
- The `v4.0.0` container image was not published at tag time; the `Dockerfile` path is fixed on `main`.

Addressed in a follow-up on the same branch:

- The legacy path scans now use `git grep`.
- `tests/python/test_bindings.py`, `test_tensor.py`, and `test_canonfs.py` use the installed `t81` package and run in the Python Wheels workflow.
- `docs/status/PROJECT_CONTROL_CENTER.md`, `docs/status/IMPLEMENTATION_MATRIX.md`, and `docs/BUILDABLE_NEXT_STEPS.md` were corrected for the MCP classification and the accepted RFC-00D1 contract.
- The Windows sparse checkout includes the status anchor docs that `t81_status_anchor_sync_test` reads.

## 7. Next Gate

Finish reviewing hosted CI on PR `#993` and decide whether to merge it. After that, retire the overlapping `#991`, `#992`, and `#956`, rerun the Dependabot PRs, and review `#983` separately against the `v4.0.0` substrate boundary and `DEC-004`.
