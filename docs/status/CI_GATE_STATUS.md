# CI Gate Status

Status: Active
Last Updated: 2026-12-14
Owner: @t81dev
Reference Mode: Rolling operational status page
Current Main Head: Track current `main` in GitHub; do not treat this page as a single-SHA release snapshot


## November 13 enforcement and CI audit

- **Retained PR #537 boundary limitation:** The merged PR #537 experiment found that the configured CanonFS text-policy hook allowed its denied, revoked, and malformed-policy output cases. Historical entries below do not establish enforcement at that boundary; no full inventory or system-wide security result is claimed.
- **Repaired `main` (`fce139671d2e462b1c7f957139e1664b3b244e1f`, PR #782 merged) observed CI posture (partial at 2026-11-13 inspection):**
  - Passing: `Format Check` (`43548962309`), `Documentation` (`43548962360`), and `pages build and deployment` (`43548961304`).
  - In progress at inspection: `CodeQL` (`43548962422`), `Cross-Platform Determinism Verification` (`43548962321`), `T81 Speed Oracle` (`43548962307`), and `QEMU Boot (x86_64)` (`43548962276`).
  - Failing: `T81 Foundation CI` (`43548962310`) failed on `lint / spec & docs` (`132306728299`) and `quality gate / required` (`132306799772`) (upstream `lint / spec & docs` failure prevented Windows jobs from running in `43548962310`); `AI Experiments CI` (`43548962318`) failed on stale AI status document freshness prior to PR #784 merging.
- **Historical pre-merge `main` (`fbfe4f5a2d4439f5ff479014301560764de39c99`) and PR #782 (`fix/windows-ci-baseline-repairs`, now merged) observed CI posture:**
  - Pre-merge `main` (`fbfe4f5a2d4439f5ff479014301560764de39c99`): Passing were `Format Check` (`43426313414`), `CodeQL` (`43426313318`), `Cross-Platform Determinism Verification` (`43426313339` / `43427773138`), `Documentation` (`43426313303`), and `pages-build-deployment` (`43426311828`); failing was `T81 Foundation CI` (`43426313391`) on `build / windows-x86_64 / clang-cl` (`131890862407`), `build / windows-x86_64 / msvc` (`131890862560`), and `quality gate / required` (`131907428729`).
  - Pre-merge PR #782 at `125a1897b7e7e068ef6d576d97c487295c7203a7`: `T81 Foundation CI` (`43419383525`) passed **404/404** CTest tests on both `build / windows-x86_64 / msvc` (`131867735744`) and `build / windows-x86_64 / clang-cl` (`131867735702`). Subsequent test/audit commits up to `c1fddc53dd03990b3475f5986ba4e53d8a12c00e` (merged into `main` as `fce139671d2e462b1c7f957139e1664b3b244e1f`) did not have a completed post-merge Windows CI run at inspection.
  - Pre-merge PR #782 at `c1fddc53dd03990b3475f5986ba4e53d8a12c00e`: `AI Experiments CI` run [43529007245](https://github.com/t81dev/t81-foundation/actions/runs/43529007245/job/132241756918) (job `132241756918`) failed at `Validate AI status document freshness` (`age_days=8 > max_age_days=7` on `AI_RFC_BACKLOG.md`, `CI_WORKFLOW_CONFIRMATION.md`, and `CI_GATE_STATUS.md`), independent of PR #782's code changes.
- **Historical table limitation:** The `Repro Ledger` (`2026-02-28`) and `Governance and Hygiene Gates` (`2026-03-05`) status tables below are retained historical records and should not be read as newly re-verified at `fbfe4f5a2` or `fce139671d` beyond the runs explicitly cited above.


## Purpose

Provide a standing, day-to-day view of CI gate health across the current workflow set:
required gates, informational gates, known failures, flaky-test inventory, and
the benchmark guardrail signal. This document is not release-specific and should
avoid pinning itself to one transient SHA unless a dated incident is being recorded.

For release-specific gate evidence against a candidate SHA, see
`archive/records/audits/RELEASE_READINESS_PACKET_2026-03.md`.

## Branch Protection: Required Contexts

These contexts must be `completed` + `success` on any candidate SHA before a
GO decision can be stamped.

| Context | Workflow | Required | Current Expectation |
| :--- | :--- | :--- | :--- |
| `quality gate / required` | `ci.yml` | **Yes** | Must complete `success` on candidate `main` SHAs |
| `Analyze (cpp)` | `codeql.yml` | **Yes** | Must complete `success` on candidate `main` SHAs |

Verification command:

```sh
gh api repos/t81dev/t81-foundation/branches/main/protection \
  --jq '.required_status_checks.contexts'

gh api repos/t81dev/t81-foundation/commits/<sha>/check-runs
```

## Informational Gates (Non-Required)

These run on every push/PR but are not branch-protection blocking. Failures are
tracked here and must be addressed unless explicitly deferred.

| Gate | Workflow | Expected Role | Notes |
| :--- | :--- | :--- | :--- |
| `gate / t81lang cross-arch bit-identity` | `ci.yml` | Push/PR informational | T81Lang compiler output bit-identical across x86_64 and arm64 |
| `gate / t3k cross-arch bit-identity` | `ci.yml` | Push/PR informational | T3K workload bit-identical across architectures |
| `gate / tritwise-determinism / no-simd` | `ci.yml` | Push/PR informational | Tritwise ops deterministic without SIMD |
| `gate / tritwise-determinism / avx2-asan` | `ci.yml` | Push/PR informational | Tritwise ops deterministic with AVX2 + ASAN |
| `gate / determinism repeatability / linux-x86_64 / clang` | `ci.yml` | Push/PR informational | Same-machine bit-identity for VM workload signatures |
| `gate / determinism slice / linux-x86_64 / clang` | `ci.yml` | Push/PR informational | Full determinism slice on Linux/x86_64/clang |
| `gate / axion epoch determinism / linux-x86_64 / clang` | `ci.yml` | Push/PR informational | Experimental TernaryOS + DPE parity lane |
| `cross-compile / linux-armv9 / gcc (informational)` | `ci.yml` | Push/PR informational | ARMv9 cross-compile build; `continue-on-error: true` |
| `experimental architectures / group anchor` | `ci.yml` | Scheduled informational | Anchor job for nightly experimental gates |
| `experimental / oneapi sycl sanity` | `ci.yml` | Scheduled informational | Intel oneAPI SYCL compile check; `continue-on-error: true` |
| `experimental / ascend cann sanity` | `ci.yml` | Scheduled informational | Ascend CANN toolchain check; opt-in via `T81_ENABLE_ASCEND_CI` |
| `build / macos-x86_64 / gcc` | `ci.yml` | Push/PR informational | Standard build lane |
| `build / macos-arm64 / clang` | `ci.yml` | Push/PR informational | Standard build lane |
| `build / linux-x86_64 / gcc` | `ci.yml` | Push/PR informational | Standard build lane |
| `build / linux-x86_64 / clang` | `ci.yml` | Push/PR informational | Standard build lane |
| `build / linux-arm64 / clang` | `ci.yml` | Push/PR informational | Standard build lane |
| `build / windows-x86_64 / msvc` | `ci.yml` | Push/PR informational | Watch closely; portability-sensitive lane |
| `build / windows-x86_64 / clang-cl` | `ci.yml` | Push/PR informational | Watch closely; portability-sensitive lane |
| `build / sanitizers` | `ci.yml` | Push/PR informational | ASAN + UBSAN build |
| `static analysis / clang-tidy` | `ci.yml` | Push/PR informational | |
| `fuzzing / frontend` | `ci.yml` | Push/PR informational | Frontend fuzz harness |
| `formal verification / ternary logic` | `ci.yml` | Push/PR informational | |
| `benchmark / linux-x86_64` | `bench.yml` | Primary push-sensitive benchmark lane | Main benchmark-sensitive workflow |
| `benchmark / vm workload gate` | `bench.yml` | Primary push-sensitive benchmark lane | Guardrail: VM workload dispatch/native ratio |
| `cxx-std / linux-x86_64 / clang / ON` | `ci.yml` | Push/PR informational | C++23 feature set |
| `cxx-std / linux-x86_64 / clang / OFF` | `ci.yml` | Push/PR informational | C++20 feature set |
| `governance-metrics` | `ci.yml` | Push/PR informational | Determinism claim registry check |
| `lint / spec & docs` | `ci.yml` | Push/PR informational | Markdown links + spec structure |
| `contract-sync` | `runtime-contract.yml` | Cross-repo contract lane | Kept standalone because it validates `t81-vm` alignment and has manual-approval semantics |
| `format / clang-format` | `format.yml` | Push/PR informational | |
| `architecture / invariants (informational)` | `ci.yml` | Push/PR informational | |
| `product / deterministic profile enforcement` | `ci.yml` | Push/PR informational | Consolidated deterministic-profile static/file checks |
| `product / dcp integrity (informational)` | `ci.yml` | Push/PR informational | |
| `build` (GitHub Pages / Jekyll) | `documentation.yml` | Documentation-only informational | Keep non-blocking unless release policy changes |

## Benchmark Workflow Split

| Workflow | Role | Trigger Posture |
| :--- | :--- | :--- |
| `bench.yml` | Main benchmark-sensitive lane | Push/PR |
| `benchmark_packed_trit_vector.yml` | Specialist packed-trit benchmark lane | Scheduled + manual |
| `inference-bench.yml` | Specialist inference/reporting benchmark lane | Scheduled + manual + release tags |
| `repro-ledger.yml` | Long-running reproducibility ledger | Scheduled |

## Operational Notes (2026-04-01)

- **This page is now a rolling status page instead of a frozen SHA snapshot** —
  use GitHub for exact per-run state, and use this document for workflow purpose,
  required-vs-informational classification, and known control concerns.
- **Deterministic-profile enforcement is now part of `ci.yml`** — the old standalone
  workflow has been folded into the consolidated CI surface as
  `product / deterministic profile enforcement`.
- **Benchmark lanes are intentionally split by role** — `bench.yml` is the only
  push-sensitive benchmark workflow, while packed-trit, inference, and repro-ledger
  lanes are now specialist scheduled/manual workflows.
- **`runtime-contract.yml` remains standalone on purpose** — it enforces cross-repo
  runtime contract alignment and supports a manual approval path for intentional
  marker changes, so it should not be treated as duplicate in-repo CI.

## Operational Notes (2026-03-26, historical snapshot)

- **Historical note from the 2026-03-26 update window** —
  `Format Check` and `runtime-contract` had already completed successfully on `069963ea`,
  while `T81 Foundation CI`, `CodeQL`, and `Cross-Platform Determinism Verification`
  were still in progress at the time of that update.
- **Recent CI work has been dominated by portability closure rather than product regressions** —
  the main fixes since 2026-03-22 have been Windows/MSVC, Windows/clang-cl, Linux/ARM64,
  and QEMU workflow hardening. Treat new portability failures as immediate-fix items.
- **Pages build is no longer the headline issue** — the active control concern is keeping
  the required contexts boring on `main` while the handoff and RFC-00D1 work settles.

## Operational Notes (2026-03-22, axion integration)

- **axion_agent_invoke_policy_test added** — 9 assertions covering the Axion policy
  enforcement path at the AgentInvoke VM runtime boundary ([AI-01..05]). Closes the
  runtime-integration evidence gap identified in `DRIFT_DECOMPOSITION.md`. Test count
  advances from 405 to **406/406 passing**.
  Evidence: `tests/cpp/axion_agent_invoke_policy_test.cpp`.

## Operational Notes (2026-03-22)

- **Track K — HostFloat result-rep fix** — `vm/tensor_helpers.cpp` native unary fast paths
  (`native_tensor_unary_exp_direct`, `_silu_direct`, `_softmax_direct`) were incorrectly tagged
  `ExactInt`; corrected to `HostFloat`. `strict_core_eligible()` guard added before
  `has_canonical_fixed_data()` in 7 locations across `matmul.hpp`, `reduce.hpp`, `unary.hpp`,
  `llama.hpp` to prevent O(N) DFixed canonical-fixed cache builds for HostFloat tensors.
  Chained `WeightsLoad → TExp → TMatMul` benchmark added; end-to-end path verified.
  Evidence: `archive/records/status-history/TRACK_K_RESULT_REPRESENTATION_EVIDENCE_2026-03-22.md`.
- **Track L — HostFloat matmul fast path** — `ops::matmul` now uses plain IEEE float multiply
  (not `deterministic_fma`) when `result_class == HostFloat`, and constructs the output tensor via
  `from_host_float_data` to skip the eager O(N) DFixed cache build.
  Chained `WeightsLoad → TExp → TMatMul` drops from ~4 160 ms/iter to **0.0073 ms** at 64 elements
  (10–873× faster than binary BigInt reference at sizes 64–4096).
  Evidence: `archive/records/status-history/TRACK_L_HOSTFLOAT_MATMUL_EVIDENCE_2026-03-22.md`.
- **Test count: 405/405** — 1 new test for native T81Float decimal conversion (Track J), plus
  3 updated assertions (TExp/TSiLU/TSoftmax HostFloat class); all passing on AArch64.
- RFC-00BB §6.3 updated with Track K/L execution evidence and benchmark numbers.

## Operational Notes (2026-03-19)

- **Axion epoch scheduler/audit parity promoted into CI** — new
  `gate / axion epoch determinism / linux-x86_64 / clang` lane builds the
  TernaryOS + DPE epoch tests and hard-fails on pooled-vs-unbounded divergence
  for execution and audit outcomes.
- **Governance alignment refreshed** — the determinism registry, enforcement
  matrix, project control center, and system-status pages now reference the new
  epoch proof lane as part of the governed non-DCP enforcement story for the
  experimental Axion/TernaryOS boundary.

## Operational Notes (2026-03-15)

- **RFC-0031 + RFC-0032 accepted** — All 5 AI subsystem promotion phases complete.
  New test targets added to CMake: `backend_adapter_test` (Phase 4), `t81_determinism_evidence_test` (Phase 5).
- **AI conformance suite expanded to 27 programs** — Added `spec/conformance/ai/`: `attn-determinism.t81`, `qmatmul-scale-order.t81`, `embed-bounds-check.t81`.
- **Axion event registry created** — `spec/supplemental/axion-event-registry.md` is now the normative source for `model_load`, `attn_guard`, `qmatmul_guard`, `ai_exec_gate` identifiers.
- **ai-opcode-phase1-conformance.md**: `phase_status` advanced to `spec_conformant`.
- **Test count**: 344/344 tests passing after build system fix (→ see 2026-03-22 for current count) (stale CMake generator mismatch in asio/googlebenchmark/ftxui subbuilds cleared; Ninja reconfigure). R-18 closed.
- **RFC-0002 accepted** — DEC §11 (Conformance Tests) fulfilled; stub replaced with concrete program references.
- **RFC-00A series finalized** — 00A0/A1/A5/A8 superseded; 00A3/A4/A6 accepted.

## Operational Notes (2026-03-14)

- **PR #448 merged** — Restored canonical `ci.yml` from `restore-to-main-293223a8` with three targeted fixes:
  - lychee pinned to v0.18.1; `--root-dir` set to absolute `${{ github.workspace }}`; `github.com/ggerganov/*` excluded (GitHub rate-limits CI runners); `docs/governance/policies/AGENTS.md` removed from inputs (covered by glob)
  - CLI manual path corrected: `docs/guides/cli-user-manual.md` → `docs/user-guide/reference/cli-user-manual.md`
  - `timeout-minutes` added to all jobs that were missing them (prevents Homebrew/runner hangs blocking the queue)
- **New gates in canonical workflow**: `gate / determinism repeatability`, `cross-compile / linux-armv9 / gcc`, nightly experimental gates (`oneapi-sycl-sanity`, `ascend-cann-sanity`)
- **`T81String::serialize_canonical()` added** (PR #446 / `bda2f089`) — fixed `CanonHash<T81String>` falling to raw-bytes SSO-buffer fallback, causing non-deterministic hashes; resolved `t81_determinism_containers_test` failure; test count now 338/338

## Operational Notes (2026-03-06)

- Added CI gate `gate / determinism repeatability / linux-x86_64 / clang` to
  enforce same-machine bit-identity for
  `vm_workload_determinism_signatures.log` across repeated runs.
- Promoted `gate / t3k cross-arch bit-identity` and
  `gate / t81lang cross-arch bit-identity` to required quality-gate
  dependencies.
- Added architecture coherence invariant check:
  `scripts/ci/check_architecture_coherence.py`.

## Known Failures

### macOS arm64 runner not acquired — Open (2026-12-14)

| Field | Value |
| :--- | :--- |
| **Workflow** | `ci.yml` (`T81 Foundation CI`) run [49284778896](https://github.com/t81dev/t81-foundation/actions/runs/49284778896) (#5144, push to `main`) |
| **SHA** | `2c1f5f9d5a1f141117ce1a9cbd7904c0edd4c36a` (`fix(cli): spin findings, model intake custody, external consumer path (#985)`) |
| **Observed symptom** | `quality gate / required` (job `151659362417`) failed. `needs.build-and-test.result` was `abandoned`. The gate also saw `skipped` for jobs that `need: build-and-test` (`deterministic-profile-enforcement`, `t3k-cross-arch-bit-identity`, `t81lang-cross-arch-bit-identity`). |
| **Cancelled leg** | `build / macos-arm64 / clang` (job `151647024017`) `conclusion=cancelled`, `runner_id=0`, `runner_name` empty, `steps` empty, logs HTTP 404. Created and started `2026-12-14T12:37:04Z`, completed `2026-12-14T12:52:04Z` (15 minutes). Check-run annotations: "The job was not acquired by Runner of type hosted even after multiple attempts" and "Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times." |
| **Other legs** | The other six `build-and-test` legs succeeded (`linux-x86_64` gcc and clang, `linux-arm64` clang, `macos-x86_64` gcc, `windows-x86_64` msvc and clang-cl). `determinism / macos-arm64` on the same SHA succeeded, so macOS arm64 capacity was not uniformly unavailable. |
| **Classification** | GitHub-hosted runner acquisition failure. No workflow step ran, so this is not a test or build regression from #985. |
| **Decision needed** | Re-run [run 49284778896](https://github.com/t81dev/t81-foundation/actions/runs/49284778896). Do not treat `abandoned` as success, and do not drop the macOS arm64 leg from the required `build-and-test` matrix to clear this SHA. The build lanes in the informational table above are not separate branch-protection contexts; one cancelled matrix leg fails `quality gate / required`. |
| **Blocking** | Yes, until that run is re-run to success or a later `main` SHA completes `quality gate / required` with every `build-and-test` leg successful. |

### Windows CI Baseline & AI Status Freshness — Active (2026-11-13)

| Field | Value |
| :--- | :--- |
| **Workflows** | `ci.yml` (`T81 Foundation CI`), `ai-experiments-ci.yml` (`AI Experiments CI`) |
| **Observed Runs** | Historical pre-merge `main` (`fbfe4f5a2`): `43426313391` failed on `build / windows-x86_64 / clang-cl` (`131890862407`), `build / windows-x86_64 / msvc` (`131890862560`), `quality gate / required` (`131907428729`). Pre-merge PR #782 (`c1fddc53d`): `43529007245` (job `132241756918`) failed `Validate AI status document freshness` (`age_days=8 > max_age_days=7`). Repaired `main` (`fce139671d`, PR #782 merged): `43548962310` failed at `lint / spec & docs` (`132306728299`) and `quality gate / required` (`132306799772`), and `43548962318` failed on stale AI status docs prior to PR #784 merging. |
| **Resolution Path** | PR #782 merged into `main` (`fce139671d`) to address the Windows CI baseline; PR #784 (`docs/refresh-ai-status-docs-2026-11-13`) refreshes `AI_RFC_BACKLOG.md`, `CI_WORKFLOW_CONFIRMATION.md`, and `CI_GATE_STATUS.md`. |
| **Blocking Release** | Yes — `quality gate / required` is a required branch-protection context on `main`. |

### TLOADHASH Tests — Closed (2026-03-15)

| Field | Value |
| :--- | :--- |
| **Tests affected** | `t81_vm_tloadhash_conformance_test`, `t81_vm_tloadhash_canonical_fixed_test`, `t81_vm_tloadhash_decodefault_determinism_matrix_test` |
| **Symptom** | Tests appeared as SEGFAULTs; root cause was stale CMake generator mismatch (Unix Makefiles vs Ninja) in asio-subbuild, googlebenchmark-subbuild, and ftxui-subbuild caches |
| **Classification** | Closed — not a code defect; build environment issue only |
| **Resolution** | Cleared stale subbuild caches; reconfigured with default Ninja preset; all 3 tests pass. 344/344 passing. |
| **Blocking Release** | No — resolved |
| **Tracking** | R-18 closed in `docs/status/ACTIVE_RISKS.md` |

### Jekyll Pages Build — Resolved on Current Main

| Field | Value |
| :--- | :--- |
| **Workflow** | `documentation.yml`, `pages-build-deployment` |
| **Gate** | `Documentation` (`43426313303`), `pages-build-deployment` (`43426311828`) on `main` (`fbfe4f5a2`) |
| **Classification** | Resolved on `main` (`fbfe4f5a2`); historical `run 22514402961` Liquid error in `third_party/llama.cpp` no longer reproduces after `_config.yml` exclusion |
| **Decision** | DEC-005 in `docs/status/DECISION_LOG.md` |
| **Blocking Release** | No |

### 2026-03-14 CI Incident — Resolved

| Field | Value |
| :--- | :--- |
| **Affected SHA(s)** | Multiple pre-PR #448 runs on `fix-ci-broken-links-lychee` |
| **Observed Symptoms** | (1) lychee v0.23.0 tokio channel panic (exit 101, `SendError`); (2) `--root-dir .` rejected as non-absolute path in lychee v0.18.1; (3) `docs/governance/policies/AGENTS.md` treated as URL; (4) GitHub 429 rate-limit on `github.com/ggerganov/*` links; (5) CLI docs steps failing with `missing CLI manual: docs/guides/cli-user-manual.md`; (6) `t81_determinism_containers_test` failing — `CanonHash<T81String>` falling to SSO raw-bytes hash; (7) macOS x86_64 GCC benchmark job hanging 26+ min on `brew install` |
| **Root Causes** | lychee version not pinned (defaulted to v0.23.0 which has a tokio panic bug); relative `--root-dir`; CLI manual moved but path not updated; `T81String` had no `serialize_canonical()`, causing non-deterministic hash via uninitialized SSO bytes; no `timeout-minutes` on benchmark and other jobs |
| **Fixes Applied** | `bda2f089` (T81String::serialize_canonical() + CI fixes); PR #448 (canonical ci.yml restore with lychee v0.18.1 pin, absolute root-dir, ggerganov exclude, correct CLI path, all job timeouts) |
| **Validation** | PR #448 merged to main as `b566bff8`; 338/338 tests passing |

### 2026-03-05 CI Incident — Resolved

| Field | Value |
| :--- | :--- |
| **Affected SHA(s)** | `401a049e`, `b20934be` pre-fix window |
| **Observed Symptoms** | `T81 Foundation CI` matrix failures across clang/sanitizers/fuzz/clang-tidy; `Format Check` fallback scanning full tree |
| **Primary Root Cause** | Corrupted `include/t81/support/expected.hpp` fallback implementation (malformed class body) |
| **Secondary Root Cause** | `format.yml` checkout depth too shallow for `HEAD^..HEAD` diff on push |
| **Fixes Applied** | `57f1a96c` (restore `expected.hpp` fallback), `b20934be` (`format.yml` `fetch-depth: 2`) |
| **Validation** | Local clean build + `ctest` 338/338 pass; `T81 Foundation CI` success on run `22722029938`; `CodeQL` success on run `22722029925` |

## Benchmark Guardrail Signal

| Gate | Current Threshold | Last Status | Notes |
| :--- | :--- | :--- | :--- |
| `benchmark / vm workload gate` — dispatch/native ratio | Enforced (threshold in `bench.yml`) | Pass ✅ | Guardrail verifies that VM workload dispatch does not regress below the established native-execution ratio. Alert threshold: >5% regression vs. baseline |

**Variability note:** Benchmark results are sensitive to runner environment.
If two consecutive runs on identical environments diverge by >5%, revisit the
guardrail threshold. See `R-09` in `docs/status/ACTIVE_RISKS.md`.

## Flaky Test Inventory

No known flaky tests as of 2026-02-28. If a flaky test is identified:

1. Open a tracking issue referencing the test name, failure mode, and
   reproduction frequency.
2. Add an entry to this section with the issue link.
3. If flakiness is environment-specific, note the environment constraint.

| Test | Failure Mode | Frequency | Environment | Issue | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| (none) | — | — | — | — | — |

## Repro Ledger

Long-running reproducibility evidence is managed by the `repro-ledger.yml`
workflow. The repro ledger records canonical output hashes for key workloads
across platforms.

| Workload | Last Ledger Update | Status |
| :--- | :--- | :--- |
| T81Lang compiler repro gate | 2026-02-28 | Pass ✅ |
| T3K cross-arch bit-identity | 2026-02-28 | Pass ✅ |
| Tritwise determinism slices | 2026-02-28 | Pass ✅ |

Repro hash refresh is automated via `t81lang-repro-hash-refresh.yml` and
`scripts/ci/t81lang_repro_gate.py`.

## Stdlib Surface Baseline Gate

The stdlib surface baseline CI gate (`check_stdlib_surface_baseline.py`) is
wired into `ci.yml` and the governance hygiene check. It enforces that the
module surface of `lang/stdlib/std/` matches the declared baseline.

| Gate | Last Status |
| :--- | :--- |
| `check_stdlib_surface_baseline.py` | Pass ✅ |
| `check_stdlib_promotion_snapshot.py` | Pass ✅ |

## Governance and Hygiene Gates

| Gate | Script | Last Status |
| :--- | :--- | :--- |
| Governance policy structure / license / artifact | `check_root_structure.py`, `check_readme_naming.py` | Pass ✅ |
| Docs governance hygiene | `check_docs_governance_hygiene.py` | Pass ✅ |
| Public API semver lock | `check_public_api_semver.py` | Pass ✅ (lock refreshed 2026-03-05) |
| RFC lifecycle hygiene | `check_rfc_lifecycle_hygiene.py` | Pass ✅ |
| TISC v1.1.0 freeze integrity | `check_tisc_freeze_integrity.py` | Pass ✅ |
| Architecture target table vs. CMake | `check_architecture_targets.py` | Pass ✅ |
| Workflow action pinning policy | `audit_workflow_actions.py` | Pass ✅ |
| Workflow permissions policy | `audit_workflow_permissions.py` | Pass ✅ |
| C2 month-close check | `c2_month_close_check.py` | Pass ✅ |
| C2 month-close preflight | `c2_month_close_preflight.py` | Pass ✅ |

## Cadence

- Update this document when any gate transitions from pass to failure (or vice
  versa) on `main`.
- Refresh workflow-purpose notes and known-failure entries whenever the CI
  topology or control posture changes materially.
- Benchmark guardrail and stdlib baseline gates reviewed at C2 month-close.

## Cross-References

- `archive/records/audits/RELEASE_READINESS_PACKET_2026-03.md`
- `archive/records/audits/RECENT_COMMIT_AUDIT_2026-03-05.md`
- `docs/status/DECISION_LOG.md` (DEC-005 — Jekyll deferred)
- `docs/status/ACTIVE_RISKS.md` (`R-07` — portability churn; `R-09` — benchmark variability)
- `.github/workflows/ci.yml`
- `.github/workflows/codeql.yml`
- `.github/workflows/bench.yml`
- `.github/workflows/repro-ledger.yml`

## Versioning Statement

This document is an operational CI health artifact. It does not override `/spec`,
freeze policy, or determinism registry boundaries.
