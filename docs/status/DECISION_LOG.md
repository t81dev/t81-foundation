# Decision Log

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Decision Log](#decision-log)
  - [Purpose](#purpose)
  - [Decision Format](#decision-format)
  - [Decisions](#decisions)
    - [DEC-001 — TISC ISA Frozen at v1](#dec-001-—-tisc-isa-frozen-at-v1)
    - [DEC-004 — RFC-0026 Phase-1 Opcode Set Extended: WLOAD, GATHER, SCATTER](#dec-004-—-rfc-0026-phase-1-opcode-set-extended-wload-gather-scatter)
    - [DEC-003 — Documentation Content-Based Reorganization](#dec-003-—-documentation-content-based-reorganization)
    - [DEC-002 — T81Lang Implementation Maturity Promoted to Beta](#dec-002-—-t81lang-implementation-maturity-promoted-to-beta)
    - [DEC-003 — llama.cpp Integration Classified as Governed Non-DCP](#dec-003-—-llamacpp-integration-classified-as-governed-non-dcp)
    - [DEC-004 — t81_llama_adapter Remains Internal / Build-Only](#dec-004-—-t81_llama_adapter-remains-internal--build-only)
    - [DEC-005 — Jekyll Pages Build Failure Classified as Deferred](#dec-005-—-jekyll-pages-build-failure-classified-as-deferred)
    - [DEC-006 — March 2026 Release Candidate: GO on `1ec312e3`](#dec-006-—-march-2026-release-candidate-go-on-`1ec312e3`)
    - [DEC-007 — Test Suite Deduplication (Sprint Close 2026-02-28)](#dec-007-—-test-suite-deduplication-sprint-close-2026-02-28)
    - [DEC-008 — CodeQL Push Trigger Added to `main`](#dec-008-—-codeql-push-trigger-added-to-`main`)
    - [DEC-009 — Restore `expected.hpp` Fallback and Harden Format Diff Logic](#dec-009-—-restore-`expectedhpp`-fallback-and-harden-format-diff-logic)
    - [DEC-010 — Close BG-07 via Deterministic BigInt Transport and Fail-Closed Narrowing](#dec-010-—-close-bg-07-via-deterministic-bigint-transport-and-fail-closed-narrowing)
    - [DEC-006 — Deterministic Math Implementation for Test Coverage](#dec-006-—-deterministic-math-implementation-for-test-coverage)
    - [DEC-011 — Fix CanonHash\<T81String\> Non-Determinism via serialize_canonical()](#dec-011-—-fix-canonhash\<t81string\>-non-determinism-via-serialize_canonical)
    - [DEC-012 — Restore Canonical ci.yml and Apply CI Hardening Fixes](#dec-012-—-restore-canonical-ciyml-and-apply-ci-hardening-fixes)
    - [DEC-013 — Extract IRGenerator to .cpp and Fix SA Dispatch Ordering](#dec-013-—-extract-irgenerator-to-cpp-and-fix-sa-dispatch-ordering)
    - [DEC-014 — TLOADHASH Null-CanonFS: set_canonfs_root() API + Explicit Driver Attachment](#dec-014-—-tloadhash-null-canonfs-set_canonfs_root-api-+-explicit-driver-attachment)
    - [DEC-015 — Conditional single-use CI-gate exception for PR #775 (SCG-08 Gate 1 evidence repair)](#dec-015-—-conditional-single-use-ci-gate-exception-for-pr-#775-scg-08-gate-1-evidence-repair)
    - [DEC-015-C1 — Proposed factual erratum: CI job timeout versus CTest duration](#dec-015-c1-—-proposed-factual-erratum-ci-job-timeout-versus-ctest-duration)
    - [DEC-015-C1-A — Maintainer approval of factual erratum](#dec-015-c1-a-—-maintainer-approval-of-factual-erratum)
    - [DEC-015-C2 — Post-PR #776 baseline reconciliation and single-use PR #775 integration authorization](#dec-015-c2-—-post-pr-#776-baseline-reconciliation-and-single-use-pr-#775-integration-authorization)
  - [Log Maintenance](#log-maintenance)
  - [Cross-References](#cross-references)
  - [Versioning Statement](#versioning-statement)

<!-- T81-TOC:END -->


Status: Active
Last Updated: 2026-03-19
Owner: Project Management / Governance
Version: 1.0.0

## Purpose

Provide a canonical, chronological record of key program decisions: what was
decided, by whom, when, what alternatives were considered, and the rationale.
This log is the authoritative source for decision provenance.

## Decision Format

Each entry records:
- **Decision ID** — sequential, prefix `DEC-`
- **Date (UTC)** — when the decision was made
- **Approver** — who stamped the decision
- **Category** — Governance / Architecture / Release / Implementation / Operational
- **Decision** — the specific action or ruling
- **Alternatives Considered** — what other paths were evaluated
- **Rationale** — why this path was chosen
- **References** — related artifacts

---

## Decisions

---

### DEC-001 — TISC ISA Frozen at v1

**Date (UTC):** Pre-2026 (historical)
**Approver:** @t81dev
**Category:** Architecture

**Decision:** The TISC ISA (`spec/tisc-spec.md`) is frozen at v1. No normative
changes to opcode semantics, encoding, or behavior may be made without a major
version bump.

**Alternatives Considered:**
- Rolling versioned spec with backward-compatible amendments.
- Separate ISA versions for experimental and production paths.

**Rationale:** Bit-exact reproducibility requires a stable ISA substrate. Any
opcode change invalidates existing canonically reproducible programs. Freeze
provides the foundation for the Deterministic Core Profile (DCP) guarantee.

**References:**
- `spec/tisc-spec.md`
- `docs/governance/FREEZE_ENFORCEMENT.md`
- `docs/process/product/DETERMINISTIC_CORE_PROFILE.md`

---

### DEC-004 — RFC-0026 Phase-1 Opcode Set Extended: WLOAD, GATHER, SCATTER

**Date (UTC):** 2026-03-07
**Approver:** @t81dev
**Category:** Implementation

**Decision:** Extend the RFC-0026 AI-Native Inference Opcodes phase-1 implementation to
include the three remaining opcodes: `WLOAD` (weight tensor load with Axion policy gate),
`GATHER` (sparse row-gather from rank-2 tensor), and `SCATTER` (non-mutating scatter-add
of rank-1 source into rank-2 destination). All six phase-1 opcodes (`ATTN`, `QMATMUL`,
`EMBED`, `WLOAD`, `GATHER`, `SCATTER`) now have full VM dispatch, tensor kernel
implementations, checked wrappers, contract predicates, and dedicated conformance tests
with deterministic output hashes.

**Alternatives Considered:**
- Defer WLOAD/GATHER/SCATTER to a separate RFC-0026 phase-2 milestone.
- Implement only WLOAD and leave gather/scatter for later.

**Rationale:** RFC-0026 explicitly specifies all six opcodes as the phase-1 set. Delivering
them together ensures the conformance suite is complete, the Axion policy event path is
exercised for all AI opcodes, and downstream work (T81Lang lowering in AI-M6) can proceed
with a full target opcode surface.

**References:**

- `spec/rfcs/RFC-0026-ai-native-inference-opcodes.md`
- `include/t81/isa/opcodes.hpp` — `WLOAD`, `GATHER`, `SCATTER` enum entries
- `include/t81/tensor/llama.hpp` — `t81::ops::wload`, `gather`, `scatter_add` kernels
- `include/t81/tensor/contracts.hpp` — `wload_compatible`, `gather_compatible`, `scatter_compatible`
- `core/vm/tensor_helpers.cpp` — `tensor_wload_checked`, `tensor_gather_checked`, `tensor_scatter_checked`
- `core/vm/vm.cpp` — VM dispatch for WLOAD/GATHER/SCATTER
- `tests/cpp/vm_ai_phase1_wload_conformance_test.cpp`
- `tests/cpp/vm_ai_phase1_gather_conformance_test.cpp`
- `tests/cpp/vm_ai_phase1_scatter_conformance_test.cpp`
- `docs/status/AI_RFC_BACKLOG.md`

---

### DEC-003 — Documentation Content-Based Reorganization

**Date (UTC):** 2026-03-06 21:00:00Z
**Approver:** @t81dev
**Category:** Operational

**Decision:** Reorganize `/docs/` directory structure based on actual content rather than legacy naming conventions. Create `user-guide/`, `developer-guide/`, and `process/` directories to improve navigation and maintainability.

**Alternatives Considered:**
- Keep existing directory structure with only link fixes
- Minimal reorganization with only top-level directories
- Complete flattening of all documentation into single level

**Rationale:** Content-based organization improves user experience by separating user-facing documentation from developer internals. Reduces cognitive overhead and makes documentation more discoverable. Legacy structure mixed user tutorials with developer guides and process documents, creating confusion.

**References:**
- `docs/REORGANIZATION_SUMMARY.md`
- `docs/README_LINK_VERIFICATION.md`
- `docs/STATUS_FILES_AUDIT_SUMMARY.md`

---

### DEC-002 — T81Lang Implementation Maturity Promoted to Beta

**Date (UTC):** 2026-02-26 15:05:00Z
**Approver:** @t81dev
**Category:** Governance / Implementation

**Decision:** T81Lang implementation maturity is promoted to Beta. The spec
authority remains Draft (`spec/t81lang-spec.md`). This is an implementation
posture change only; it does not modify normative authority, freeze policy, or
determinism registry boundaries.

**Alternatives Considered:**
- Remain at Alpha/Experimental until spec authority also reaches Beta.
- Promote both spec and implementation simultaneously.

**Rationale:** Gate criteria TG-01 through TG-06 were all passing. BG-01
through BG-05 backlog items were closed. Determinism and conformance slices were
green. Separating implementation maturity from spec authority allows engineering
velocity while spec review continues.

**References:**
- `archive/records/status-history/T81LANG_PROMOTION_GATE.md` (full gate evidence)
- `archive/records/status-history/T81LANG_PROMOTION_GATE_SNAPSHOT.md`
- `docs/status/IMPLEMENTATION_MATRIX.md`

---

### DEC-003 — llama.cpp Integration Classified as Governed Non-DCP

**Date (UTC):** 2026-02-26
**Approver:** @t81dev
**Category:** Architecture / Governance

**Decision:** The llama.cpp integration path (`t81_llama_adapter`,
`tooling/model/llama_cpp_adapter.cpp`, CLI `llama-run`) is classified as
**governed non-DCP**. Determinism claims are bounded to practical reproducibility
evidence only and do not imply registry-Verified deterministic guarantees.
Promotion beyond governed non-DCP requires the governed AGI promotion pipeline.

**Alternatives Considered:**
- Full DCP exclusion with no reproducibility claims.
- Experimental DCP scoping with explicit reproducibility caveats.

**Rationale:** AGI-facing inference surfaces carry non-determinism risk from
model sampling, hardware FP variation, and library version churn. Classifying as
governed non-DCP maintains safety: reproducibility evidence is captured, but DCP
guarantees are not extended. Upgrade path is explicit via the governed AGI
promotion pipeline.

**References:**
- `archive/records/audits/RELEASE_READINESS_PACKET_2026-03.md` (§ AGI-Facing Boundary Classification)
- `docs/status/EXTENSION_PROFILE.md`
- `docs/status/IMPLEMENTATION_MATRIX.md`
- `spec/rfcs/RFC-0048-deterministic-surface-definition-and-governance-boundaries.md`
- `CMakeLists.txt` (`T81_EXPORT_LLAMA_ADAPTER` guard)

---

### DEC-004 — t81_llama_adapter Remains Internal / Build-Only

**Date (UTC):** 2026-02-26
**Approver:** @t81dev
**Category:** Architecture / Release

**Decision:** `t81_llama_adapter` is not exported as a package target. It
remains internal and build-only, guarded by `T81_EXPORT_LLAMA_ADAPTER` in
`CMakeLists.txt` with an explicit unsupported-error path.

**Alternatives Considered:**
- Export as an optional package target with governed-non-DCP labeling.
- Ship as a separate add-on package.

**Rationale:** Exporting a non-DCP adapter as a first-class package target risks
downstream consumers treating its outputs as DCP-guaranteed. Build-only
classification prevents this and simplifies the public API contract.

**References:**
- `CMakeLists.txt` (`T81_EXPORT_LLAMA_ADAPTER`)
- `docs/status/TASKS.md` (§ Governed llama.cpp Integration — Packaging Decision)

---

### DEC-005 — Jekyll Pages Build Failure Classified as Deferred

**Date (UTC):** 2026-02-28
**Approver:** PM / @t81dev
**Category:** Release / CI

**Decision:** The `build` (GitHub Pages / Jekyll) workflow failure on candidate
`1ec312e3` is classified as **Deferred** and does not block C++ release. Root
cause is Liquid `{{ }}` syntax in `third_party/llama.cpp` modelcard templates
causing Jekyll rendering errors.

**Alternatives Considered:**
- Block release until Pages build is green.
- Remove third_party/llama.cpp from Pages scope immediately.

**Rationale:** The Pages build failure has no impact on C++ release artifacts,
determinism guarantees, or DCP claims. The `build` workflow is non-required in
branch protection. Immediate scope-exclusion fix would require changes to
`_config.yml` or Pages configuration outside the release window. Deferring is
lower-risk than a last-minute Pages configuration change.

**Follow-Up:** Implemented root Jekyll scope control via repository `_config.yml`
to exclude `third_party/`; pending CI verification before closing risk tracking.

**References:**
- `archive/records/audits/RELEASE_READINESS_PACKET_2026-03.md` (§ Non-required failure)
- `docs/status/CI_GATE_STATUS.md`

---

### DEC-006 — March 2026 Release Candidate: GO on `1ec312e3`

**Date (UTC):** 2026-02-28
**Approver:** PM / @t81dev
**Category:** Release / Governance

**Decision:** The March 2026 release packet is stamped **GO** on candidate SHA
`1ec312e3`. Both required branch-protection contexts (`quality gate / required`,
`Analyze (cpp)`) are `completed` + `success`. Pending final @t81dev approval
stamp to convert recommendation to formal decision.

**Alternatives Considered:**
- Wait for Pages build fix before GO stamp.
- Select a different post-fix main candidate SHA.

**Rationale:** Required contexts are fully satisfied. Non-required failure
(Pages) is classified as Deferred per DEC-005. All determinism gates,
cross-arch bit-identity gates, sanitizer builds, fuzz, formal verification, and
governance-metric checks passed. Waiting for Pages fix would delay the release
window without benefit to release quality.

**References:**
- `archive/records/audits/RELEASE_READINESS_PACKET_2026-03.md`
- `docs/status/PROJECT_CONTROL_CENTER.md` (§ 4.1)

---

### DEC-007 — Test Suite Deduplication (Sprint Close 2026-02-28)

**Date (UTC):** 2026-02-28 (commit `7724578e`)
**Approver:** @t81dev
**Category:** Implementation

**Decision:** Consolidate 10 per-module `cli_std_*_fixtures_test.cpp` files into
a single parameterized `cli_stdlib_fixtures_test.cpp`. 16 files removed,
−1,780 LOC. New stdlib modules require a one-line `STDLIB_MODULES` entry.
Shared utilities extracted to `test_sig_util.hpp` and `test_fixture_util.hpp`.

**Alternatives Considered:**
- Keep per-module test files, enforce a template/generator for new modules.
- Remove duplication selectively rather than wholesale consolidation.

**Rationale:** Per-module files introduced copy-paste drift risk and made adding
new modules high-friction. A single parameterized harness with a one-line
registration point scales better and reduces maintenance surface. 285/285 tests
continue passing post-consolidation.

**References:**
- `archive/records/audits/TEST_SUITE_DEDUP_AUDIT_2026-02-28.md`
- `tests/cpp/cli_stdlib_fixtures_test.cpp`

---

### DEC-008 — CodeQL Push Trigger Added to `main`

**Date (UTC):** 2026-02-26 (commit `ad6c2777`)
**Approver:** @t81dev
**Category:** CI / Governance

**Decision:** Add `push` trigger on `main` to `.github/workflows/codeql.yml` so
that `Analyze (cpp)` runs on every merge to `main`, satisfying the required
branch-protection context.

**Alternatives Considered:**
- Run CodeQL only on schedule and PR.
- Promote a CodeQL-excluded candidate SHA.

**Rationale:** The required context `Analyze (cpp)` was not populated on `main`
push events because the workflow lacked a `push` trigger. Adding the trigger is
the minimal correct fix; alternatives would either leave the required context
unsatisfied or degrade security posture.

**References:**
- `.github/workflows/codeql.yml`
- `archive/records/audits/RELEASE_READINESS_PACKET_2026-03.md`

---

### DEC-009 — Restore `expected.hpp` Fallback and Harden Format Diff Logic

**Date (UTC):** 2026-03-05
**Approver:** @t81dev
**Category:** CI / Implementation

**Decision:** Restore `include/t81/support/expected.hpp` fallback implementation
from a known-good revision and update `.github/workflows/format.yml` checkout
configuration to `fetch-depth: 2` so push diff logic can reliably evaluate
`HEAD^..HEAD`.

**Alternatives Considered:**
- Reconstruct `expected.hpp` manually from scratch.
- Disable or relax failing CI lanes temporarily.
- Run clang-format across entire repository as a one-off mitigation.

**Rationale:** Multiple CI lanes were failing due to a malformed `expected`
fallback implementation, while `Format Check` intermittently scanned the full
tree because shallow checkout lacked `HEAD^` on push. Restoring a previously
validated fallback and fixing checkout depth addressed both failure classes
without reducing gate strictness.

**References:**
- `include/t81/support/expected.hpp` (commit `57f1a96c`)
- `.github/workflows/format.yml` (commit `b20934be`)
- `https://github.com/t81dev/t81-foundation/actions/runs/22722029938`
- `https://github.com/t81dev/t81-foundation/actions/runs/22722029925`

---

### DEC-010 — Close BG-07 via Deterministic BigInt Transport and Fail-Closed Narrowing

**Date (UTC):** 2026-03-05
**Approver:** @t81dev
**Category:** Governance / Implementation

**Decision:** Mark backlog item BG-07 as closed. Oversized integer literals now
lower to `LiteralKind::BigIntHandle`, persist through deterministic binary
transport (`Program::bigint_pool`), materialize in VM as canonical
`FractionHandle` (`BigInt/1`), and no longer silently truncate. Narrowing back
to machine `Int` remains explicitly bounded and fail-closed (`Frac2I` decode
fault on non-`int64` BigInt numerators). JIT explicitly deopts `BigIntHandle`
literals to preserve interpreter precision semantics.

**Alternatives Considered:**
- Keep BG-07 open until full native arbitrary-precision arithmetic opcodes land.
- Narrow language claim to fixed-width integers only and remove BigInt transport.
- Permit best-effort narrowing/truncation for oversized values.

**Rationale:** The primary determinism and safety defect was silent precision
loss across IR->binary->VM boundaries. The implemented path eliminates silent
truncation, preserves deterministic transport/materialization semantics, and
makes precision boundaries explicit at conversion points. This satisfies BG-07
hardening intent without deferring release hygiene on speculative opcode
expansion.

**References:**
- `docs/status/HARDENING_BACKLOG.md`
- `docs/status/BG07_PHASE2_IMPLEMENTATION_NOTES.md`
- `core/vm/vm.cpp`
- `runtime/jit/jit_compiler.cpp`
- `tests/cpp/test_vm_literal_pool_extension.cpp`

---

### DEC-006 — Deterministic Math Implementation for Test Coverage

**Date (UTC):** 2026-03-06 22:50:00Z
**Approver:** @t81dev
**Category:** Implementation

**Decision:** Implement deterministic division and power operations in the T81 math library to resolve test failures and achieve 100% test coverage while maintaining deterministic guarantees.

**Problem Statement:**
Five critical tests were failing due to `T81_DETERMINISTIC` causing division and power operations to return `nae()` (Not a Number Equivalent):
- `t81_matrix_test` - Matrix inverse operations failing
- `t81_matrix_singular_test` - Singular matrix detection failing
- `t81_core_improvements_test` - Scalar operations returning NaN
- `t81_core_features_test` - Matrix multiplication failing
- `t81_cli_stdlib_fixtures_test` - `std.math.pow(1.0, 2.0)` returning NaN instead of 1

**Alternatives Considered:**
- Disable `T81_DETERMINISTIC` flag temporarily (would compromise determinism guarantees)
- Skip failing tests in CI (would hide regressions)
- Use host math fallback with warnings (would violate deterministic contract)
- Implement full deterministic math library (chosen approach)

**Rationale:**
The deterministic math implementation preserves the project's core commitment to reproducible execution while fixing all test failures. By leveraging the existing `DFixed` arithmetic and `t81_soft_math` infrastructure, we maintain consistency with the deterministic architecture and avoid introducing non-deterministic code paths.

**Implementation:**
1. Added `t81::core::detail::div()` function using `DFixed` arithmetic
2. Added `t81::core::math::t81_soft_math::t81_div()` and `t81_pow()` wrappers
3. Updated `T81Float::div()` and `T81Float::pow()` to use deterministic implementations
4. Added template instantiations for all T81Float variants (27,9), (72,9), (18,9)

**Outcome:**
- **Before:** 319/324 tests passing (98.5% success rate)
- **After:** 324/324 tests passing (100% success rate) ✅
- All deterministic guarantees preserved
- No performance impact on non-deterministic builds
- CI now green with perfect test coverage

**References:**
- `include/t81/math/t81_soft_math/t81_soft_math.hpp`
- `include/t81/types/detail/dmath.hpp`
- `include/t81/types/T81Float.hpp`
- `core/math/t81_soft_math/t81_soft_math.cpp`
- `docs/status/PROJECT_CONTROL_CENTER.md`
- `docs/status/ACTIVE_RISKS.md`

---

### DEC-011 — Fix CanonHash\<T81String\> Non-Determinism via serialize_canonical()

**Date (UTC):** 2026-03-07
**Approver:** @t81dev
**Category:** Implementation / Determinism

**Decision:** Add `serialize_canonical()` to `T81String` returning `storage_`
(the normalized string content), so `CanonHash<T>` dispatches through the
content-based path rather than the raw-bytes fallback.

**Problem:** `CanonHash<T81String>` had no specialization and no `serialize_canonical()` method. The generic `CanonHash<T>` fell through to `canon_hash81(reinterpret_cast<const void*>(&value), sizeof(T))`, which hashes `sizeof(std::string)` bytes including uninitialized SSO buffer bytes. Different `T81String` instances with identical content produced different hashes, causing `t81_determinism_containers_test` to fail (test 294 of 325).

**Alternatives Considered:**
- Add a `std::hash<T81String>` specialization using `CanonHash`.
- Specialize `CanonHash<T81String>` directly.
- Fix the raw-bytes fallback to zero-pad uninitialized bytes.

**Rationale:** Adding `serialize_canonical()` is the minimal correct fix that
aligns with the existing `CanonHash<T>` dispatch convention used by all other
T81 types. It is semantically correct (hash is over normalized content), does not
require changes to the hash infrastructure, and makes `T81String` consistent with
the rest of the type system.

**References:**
- `include/t81/types/T81String.hpp` (line 176)
- `include/t81/determinism/canon_hash81.hpp`
- Commit `bda2f089`

---

### DEC-012 — Restore Canonical ci.yml and Apply CI Hardening Fixes

**Date (UTC):** 2026-03-07
**Approver:** @t81dev
**Category:** CI / Operational

**Decision:** Restore `ci.yml` from commit `restore-to-main-293223a8` (the canonical version) and apply three targeted fixes on top: (1) pin lychee to v0.18.1 with absolute `--root-dir`, exclude `github.com/ggerganov/*`, remove `docs/governance/policies/AGENTS.md` from inputs; (2) correct CLI manual path from `docs/guides/` to `docs/user-guide/reference/`; (3) add `timeout-minutes` to all jobs that were missing them.

**Problem:** Multiple CI failures observed:
- lychee defaulted to v0.23.0 which has a tokio channel panic bug (exit 101)
- `--root-dir .` rejected as non-absolute path in lychee v0.18.1
- `docs/governance/policies/AGENTS.md` treated as a URL
- `github.com/ggerganov/*` links returned HTTP 429 (GitHub rate-limits CI runner IPs)
- CLI steps failed with `missing CLI manual: docs/guides/cli-user-manual.md`
- macOS x86_64 GCC benchmark job hung for 26+ minutes on `brew install` with no timeout

**Alternatives Considered:**
- Cherry-pick individual fixes onto the previous ci.yml without restoring canonical.
- Disable lychee entirely and rely on manual link review.
- Remove the macOS GCC matrix entry.

**Rationale:** Restoring the canonical version preserves all new jobs (determinism-repeatability, cross-compile-armv9, Windows matrix, nightly experimental arch) that were missing from the prior working version. Applying fixes as a diff makes the change reviewable and reversible. Pinning lychee to a known-good version is preferable to disabling link checking.

**References:**
- `.github/workflows/ci.yml`
- PR #448 (merged `b566bff8`)
- DEC-011 (T81String fix applied in same window)

---

---

### DEC-013 — Extract IRGenerator to .cpp and Fix SA Dispatch Ordering

**Date (UTC):** 2026-03-08
**Approver:** @t81dev
**Category:** Architecture / Implementation

**Decision:** Extract all `IRGenerator` method implementations from `ir_generator.hpp` into a new `lang/frontend/ir_generator.cpp` translation unit. Simultaneously fix the semantic analyzer's builtin dispatch ordering: move the table-driven (`kBuiltinTable`) fallback block to *after* all custom per-function SA handlers, so custom type-checking code always runs first.

**Alternatives Considered:**
- Keep IRGen as header-only (rejected — excessive compile-time cost, poor separation of concerns).
- Set `needs_custom_sa_check = true` per-function in the registry to suppress early table dispatch (rejected — fragile; requires per-function flag maintenance and still allows ordering bugs to reappear).

**Rationale:** Placing the table-driven dispatch before custom handlers silently bypassed argument-type validation (e.g., `std.math.cos("oops")` passed SA without error). Moving it to a fallback is architecturally correct: custom handlers own their type semantics; the table handles anything not covered. The `needs_custom_sa_check` field is now advisory documentation, not operative gating logic.

**References:**
- `lang/frontend/ir_generator.cpp` (new file, ~5,500 lines)
- `lang/frontend/semantic_analyzer.cpp` (table-driven fallback after custom handlers)
- commit `ccc93563`

---

### DEC-014 — TLOADHASH Null-CanonFS: set_canonfs_root() API + Explicit Driver Attachment

**Date (UTC):** 2026-03-08
**Approver:** @t81dev
**Category:** Architecture / Implementation

**Decision:** Fix the TLOADHASH null-`canonfs_driver_` SEGFAULT by adding a null-guard with hash-format validation in the VM dispatcher. Introduce `set_canonfs_root()` as a new virtual method on `IVirtualMachine` so tests and harnesses can explicitly attach a CanonFS driver without relying on env-var or CWD ambient state.

Trap taxonomy: invalid hash format → `DecodeFault`; valid hash with no driver (canonical miss) → `BoundsFault` + miss event in axion log.

**Alternatives Considered:**
- CWD auto-discovery (fall back to `.t81_canonfs` in current directory) — rejected; broke `t81_vm_ai_phase1_wload_canonfs_audit_test` when the build directory contained a stale `.t81_canonfs` from prior test runs.
- Env-var-only initialization (status quo) — insufficient; tests cannot set env vars without risking cross-test pollution.

**Rationale:** Explicit `set_canonfs_root()` avoids all ambient-state problems. Tests declare exactly what CanonFS driver they use; the VM default (no driver) is well-defined and safe. Correctly distinguishes program errors (bad hash format) from runtime misses (valid hash, no content), matching the AI-M4 contract.

**References:**
- `include/t81/vm/vm.hpp` — `set_canonfs_root()` virtual method
- `core/vm/vm.cpp` — null-guard + `Interpreter::set_canonfs_root()` implementation
- `tests/cpp/vm_tloadhash_conformance_test.cpp`, `vm_tloadhash_canonical_fixed_test.cpp`, `vm_tloadhash_decodefault_determinism_matrix_test.cpp`
- commit `7d92bb09`

---

### DEC-015 — Conditional single-use CI-gate exception for PR #775 (SCG-08 Gate 1 evidence repair)

**Date (UTC):** 2026-11-12T02:09:24Z
**Approver:** @t81dev (explicit maintainer approval to publish this exception record; **no merge authorization**)
**Category:** Governance / CI / Operational
**Target:** PR #775, head `1fe9044cb497484ecf5f89d4f1bc7581b141eae5`, base `89223724038ff7dec349343469df4ea8389ede26`
**Status:** APPROVED FOR PUBLICATION; EXCEPTION EXECUTION AND MERGE NOT AUTHORIZED

**Decision:** Approve documentation of a narrowly scoped, single-use administrative exception for PR #775 at the pinned head. The exception may be exercised **only after separate, explicit maintainer authorization to merge** and renewed verification of the PR head, base, review findings, and required-check status. A changed head or base invalidates this evaluation. Publishing this record does not waive any check, authorize an administrative override, or merge the PR.

**Policy classification:** The required `quality gate / required` check is failing. Using GitHub's `enforce_admins: false` capability would be an explicit departure from the current Hard-Fail policy in `docs/governance/ENFORCEMENT_MATRIX.md` and `docs/status/CI_GATE_STATUS.md`, not compliance with it and not a release waiver under `docs/process/product/RELEASE_DISCIPLINE.md` §4. No general precedent or standing CI waiver is created.

**Technical evidence and review:**
- Exactly four files are changed: `experiments/scg08_arithmetic_work/GATE1_IMPLEMENTATION_REPORT.md`, `evidence_schema.json`, `gate1_evidence_record.json`, and `scripts/ci/validate_scg08_gate1_evidence.py`. No C++, CMake, or CI workflow files change.
- Antigravity's external read-only technical assessment found the bounded evidence repair ACCEPTANCE READY. It ran 94 negative validator cases, 61 Draft 7 parity rejection cases, and two positive records with `jsonschema==4.26.0`. Draft 7's acceptance of integral-valued floats differs from the stricter Python validator and is disclosed; no full parity is claimed.
- Codex authored the candidate, so its local validation is author-side, not an independent review. The automated Codex GitHub review summary for head `1fe9044` reports completion with zero findings (2026-11-12T01:59:36Z). Human owner approval of the PR and final merge authorization remain distinct.
- The historical evidence-generation commit remains unverified (`evidence_generation_sha: null`); the timestamp, observations, and 179-trial count are preserved. The libc++/libstdc++ PRNG explanation reproduces smoke observations mathematically, but does not establish historical execution provenance or native Linux verification.

**Required CI and baseline comparison:**
- `Analyze (cpp)` succeeded (job `130899172378`).
- `quality gate / required` failed (job `130915725780`, run `43132315331`) because `build-and-test` failed.
- Windows MSVC failed 3/401 tests (job `130900388075`); Windows clang-cl failed 8/401 (job `130900388119`); macOS x86_64 GCC was cancelled after the 40-minute test timeout (job `130900388055`). Antigravity compared these with the pinned `main` baseline run `43022879680` and found matching failures/cancellation.
- Baseline-equivalent failures support non-regression for those specific failures only. They do **not** establish general merge safety or branch health; downstream jobs skipped because of the failing dependency remain unexecuted.

**Alternatives considered:** Hold integration until baseline Windows/macOS-GCC CI and the documented informational-versus-required gate inconsistency are repaired (strict policy compliance but delays an isolated evidence repair); silently override the required check (rejected for lack of governance traceability).

**Scope and conditions:** This approval covers publishing DEC-015 and evaluating a possible later single-use override for the pinned PR only. It does not authorize merging, changing branch protection, changing CI, ratifying draft RFC-00E1, accepting SCG-08 Gate 1, or executing Gate 2. Formal Gate 1 acceptance remains WITHHELD; Gate 2 remains **STRICT NO-GO**.

**References:** PR #775; superseded unmerged PR #766; PR #773 post-merge review §8.4; `docs/research/continuity/MASTER_CONTINUITY_CHARTER_v1.0.md`; `docs/governance/MODULE_OWNERSHIP_CHARTER.md`; CI runs `43132315331` and `43022879680`.

---

### DEC-015-C1 — Proposed factual erratum: CI job timeout versus CTest duration

**Recorded (UTC):** 2026-11-12 (exact amendment-approval timestamp pending)
**Approver:** PENDING @t81dev review; this proposed factual correction is not a new exception or merge authorization
**Category:** Governance / CI / Evidence correction
**Amends:** DEC-015, paragraph “Required CI and baseline comparison”; the original stamped text is preserved above in accordance with the append-only decision-log rule.

**Correction:** The DEC-015 phrase “cancelled after the 40-minute test timeout” is inaccurate. The `build-and-test` matrix job is subject to an **overall 40-minute job timeout** (`.github/workflows/ci.yml`, line 426: `timeout-minutes: ${{ matrix.timeout_minutes || 40 }}`). The macOS x86_64 GCC jobs were cancelled **during the CTest step when the overall job time limit was reached**. The CTest step lasted approximately **8m17s** for PR #775 (job `130900388055`, workflow run `43132315331`) and **11m03s** for the pinned baseline (job `130533549236`, workflow run `43022879680`).

**Evidence limit:** Both jobs reached the overall job timeout while CTest was active; the differing CTest durations mean that matching cancellations do **not** establish an identical test-level failure or test-level non-regression. Windows baseline-equivalent test failures are unaffected. The required `quality gate / required` remains failed; no conclusion about complete branch health, skipped downstream coverage, or general merge safety is added.

**Authorization boundary:** This erratum corrects the CI evidence description only. It does not authorize a CI bypass, publication to `main`, merging PR #776 or PR #775, ratifying RFC-00E1, accepting Gate 1, or proceeding to Gate 2.

**References:** Codex independent review of PR #776, `ci.yml:426`, PR #775 [macOS GCC job](https://github.com/t81dev/t81-foundation/actions/runs/43132315331/job/130900388055), pinned baseline [macOS GCC job](https://github.com/t81dev/t81-foundation/actions/runs/43022879680/job/130533549236).

---

### DEC-015-C1-A — Maintainer approval of factual erratum

**Date (UTC):** 2026-11-12T02:18:38.844Z
**Approver:** @t81dev (explicit approval conveyed in the maintainer conversation)
**Category:** Governance / CI / Evidence correction approval
**Decision:** Approve the factual correction recorded in DEC-015-C1, including the distinction between the overall 40-minute CI job timeout and the shorter CTest durations. DEC-015-C1's original pending-approval wording is retained for append-only provenance. This approval applies to the erratum and its publication for review; it does **not** authorize merging PR #776 or PR #775, bypassing the required quality gate, or accepting any scientific gate. Integration requires a separate explicit decision.

---

### DEC-015-C2 — Post-PR #776 baseline reconciliation and single-use PR #775 integration authorization

**Date (UTC):** 2026-11-12T02:30:53.165Z
**Approver:** @t81dev (explicit maintainer authorization)
**Category:** Governance / CI / Baseline reconciliation
**Amends:** DEC-015's target baseline and invalidation clause; preserves DEC-015, DEC-015-C1, and DEC-015-C1-A unchanged.

**Decision:** Approve the reconciled baseline `e42f30af051ee596bc03e4343c4c34cafd37e5b8` (PR #776 merge) for the single-use administrative integration exception covering PR #775 at **exact head `1fe9044cb497484ecf5f89d4f1bc7581b141eae5`**. The maintainer explicitly authorizes the administrative override of the failing `quality gate / required` and strict `BEHIND` condition for this specific PR, without rebasing or modifying the reviewed head. This is an exceptional departure from the documented Hard-Fail policy, not a finding that the required checks passed.

**Basis:** PR #776 changed only `docs/status/DECISION_LOG.md` relative to the original baseline `89223724038ff7dec349343469df4ea8389ede26` (+58/-0). All non-governance source, CMake, CI, RFC, and SCG-08 paths remained identical. Antigravity independently reconciled the unchanged four-file PR #775 patch (+264/-69; SHA-256 `082f4529c3d31d48f9be100ff15a35b7f7291c7a52e012356eb7103e6a14ab22`) as conflict-free and confirmed no new review findings. Windows MSVC 3/401 and clang-cl 8/401 failing tests matched the earlier pinned baseline; this is specific non-regression evidence, not general branch-health certification. The macOS GCC cancellation occurred during CTest at the overall 40-minute **job** timeout; CTest ran approximately 8m17s for PR #775 versus 11m03s on the original baseline, so no identical test-level failure is asserted. CI on the updated `main` baseline was still queued/in progress when reconciled; the required gate on PR #775 remained failed. No new experimental executions were authorized.

**Execution conditions:** The exception is single-use and limited to PR #775 at `1fe9044cb497484ecf5f89d4f1bc7581b141eae5`; revalidate the current PR head and mergeability immediately before the merge. This governance-only recording commit may advance `main` without changing the evaluated non-governance code baseline. Any non-governance changes to `main` or head changes before execution require a fresh assessment. Do not modify branch protection or CI configuration. Preserve the exception's provenance in this append-only record.

**Scientific boundaries:** RFC-00E1 remains draft and unratified; formal SCG-08 Gate 1 technical acceptance remains WITHHELD; Gate 2 remains **STRICT NO-GO**. Integration of evidence/schema repair does not authorize new experiments or scientific acceptance.

**References:** PR #775; PR #776; DEC-015; DEC-015-C1; DEC-015-C1-A; original base `89223724038ff7dec349343469df4ea8389ede26`; reconciled base `e42f30af051ee596bc03e4343c4c34cafd37e5b8`.

---

## Log Maintenance

- New decisions must be logged within the same PR or governance window in which
  they are made.
- Decision entries are append-only; do not edit the rationale or alternatives
  after the decision is stamped. Amendments are new entries referencing the
  original.
- Each entry must have an approver and a UTC date/time.

## Cross-References

- `docs/status/PROJECT_CONTROL_CENTER.md`
- `docs/status/RISK_REGISTER.md`
- `archive/records/audits/RELEASE_READINESS_PACKET_2026-03.md`
- `archive/records/audits/2026-03-governance-review.md`

## Versioning Statement

This log is an operational governance artifact. Entries do not override `/spec`,
freeze policy, or determinism registry boundaries.
