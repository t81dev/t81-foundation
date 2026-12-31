# Project Control Center

Status: Active
Last Updated: 2026-12-30
Owner: @t81dev
Version: 1.12.0

This is the dashboard. One page. If you need detail, follow a cross-reference.

---

## Phase

**`v4.1.0` Substrate Maintenance** — `v4.1.0` shipped on 2026-12-30 (`c732adb81`), building on the `v4.0.0` Substrate / Ecosystem Separation (`2026-12-11`). The highest-value work is keeping `main` boring, keeping status and handoff docs trustworthy, closing `CI-04` after consecutive clean nightlies, and maintaining the MCP control plane, CanonFS RFC-00D1 interchange, and offline Ed25519 receipts.

---

## Classification Note

- **DCP / verified deterministic surface**: explicitly inside the deterministic-core boundary and enforced through the registry, conformance evidence, and CI gates.
- **Governed non-DCP**: architecturally important and policy-bounded, but not yet entitled to full deterministic-surface claims.
- **Experimental / non-DCP**: outside release-grade deterministic guarantees unless later promoted through governance.

---

## Program Health

| Dimension | Status |
| :--- | :--- |
| Overall | Watch — `v4.1.0` is released (`c732adb81`); push CI and release pipelines are green, and `CI-04` stays open pending consecutive clean nightly runs on `main`. |
| Release Readiness | `v4.1.0` is released (`Release` `52882264344`, `Python Wheels` `52882264433`, `Docker` `52882264424` succeeded). Any further release is a maintainer decision governed by DCP / non-DCP / experimental boundaries and current CI evidence |
| Current Main | `abcda1190` (`#1005`) as of 2026-12-30 (`T81 Foundation CI` `52883418596` and `CodeQL` `52883418559` passed); see GitHub for later SHAs and run state |
| Open Blockers | CI-04, pending clean scheduled CI runs on `main` |
| Frozen Core | Intact — `TISC v1.9.0` (209 opcodes) and `PUBLIC_API_LOCK.json` `4.1.0`; AgentInvoke was added as a freeze exception (RFC-0015, §5.16) |
| Determinism Registry | Verified surfaces remain the only source of DCP-strength deterministic claims |
| Structural Integrity | Green — conformance, freeze, and determinism enforcement remain the governing release criteria |

---

## Open Governance Gates

| Gate | Date | State |
| :--- | :--- | :--- |
| RFC-00D1 v1 interchange contract | 2026-12-06 | **Closed** — accepted in `#948` |
| RFC-00D8 and RFC-00D9 | 2026-12-08 | **Closed** — accepted in `#961` |
| Active research holds | 2026-12-29 | **Held** — `F01` M1–M6 `STOP`, `H01`/10A `BLOCKED`, `SCG-08` Option B unauthorized, `T81-AIOPT-001` M2 `EXECUTION_BLOCKED`, `DEC-004` Horizon D planned-only |
| Deterministic-surface governance chain (RFC-0042..RFC-0053) | 2026-03-19 | **Open** — full horizontal and expansion draft layer added; backend/tritwise/epoch proof slices are now entering active CI and governance enforcement |
| C2 Month-Close execution | 2026-03-31 | **Closed** — executed 2026-03-14; post-close addendum 2026-03-16; all 6 checklist items PASS; March 2026 governance window closed clean |
| T81Lang Stable promotion | 2026-03-16 | **Closed** — language-spec stability review completed; this does not by itself promote the entire language toolchain into DCP / verified deterministic status |
| RFC-0015 agentic constructs closure | 2026-03-16 | **Closed** — agent/behavior/AGENT_INVOKE; 9/9 AC met; 16/16 assertions; tisc-spec §5.16 added |
| RFC-0011 grammar modernization closure | 2026-03-16 | **Closed** — 7/7 AC met; all features realized via RFC-0003/0007/0015/0029 |
| RFC-00A2 benchmark spec closure | 2026-03-16 | **Closed** — 6/6 AC met; BM_DeterminismValidation suite; determinism_score=1.0 |
| RFC-0031 + RFC-0032 closure | 2026-03-15 | **Closed** — both advanced to `accepted`; all 5 phases complete |
| RFC-0033 TUI closure | 2026-03-15 | **Closed** — advanced to `accepted`; all 4 phases complete; `t81 studio`/`agent`/`ui` shipped; snapshot tests + binary-size gate + user guide |
| RFC-DPE-0002 closure | 2026-03-15 | **Closed** — advanced to `accepted`; all 5 acceptance criteria met; `[DPE-02-01..05]` passing |
| RFC-0002 DEC closure | 2026-03-15 | **Closed** — advanced to `accepted`; §11 conformance tests fulfilled |
| AI A-series RFC final status | 2026-03-15 | **Closed** — 00A0/A1/A5/A8 superseded; 00A3/A4/A6 accepted |
| Axion Beta candidacy review | 2026-03-15 | **Closed** — GO stamped; P4 (§1.2) + P5 (§1.6) satisfied; AX-G01 met; 49/49 tests; review record `AXION_BETA_STABILITY_REVIEW_2026-03.md` |
| RFC sweep (0001/0003/0004/0005/0007/0009/0023/0024/0029/0030) | 2026-03-15 | **Closed** — all 10 advanced Draft → Accepted; spec/t81lang_features.md created; all remaining drafts subsequently closed 2026-03-16 |
| AX-M6 canonical reason verification | 2026-03-15 | **Closed** — 5/5 t81_test_axion_m6_canonical_reason passing; unknown fallback + action=unknown fallback fixed |
| Windows MSVC build | 2026-03-15 | **Closed** — C4996 (getenv), C4456 (local variable hiding), ir_generator vector_type shadow all resolved; /wd4996 /wd4456 added to MSVC suppressions |
| T81Graph lang-side serialization (BG-09) | 2026-05-15 | **Closed** |
| T3K spec document (T3K-S1) | 2026-04-30 | **Closed** |
| Deputy-approval policy (GOV-01) | 2026-04-30 | **Closed** |

---

## Drift Level

| Surface | Drift | Ref |
| :--- | :--- | :--- |
| TISC ISA | None | Frozen |
| Data Types | Recorded discrepancy | Frozen; audit closed 2026-02-27. `T81BigInt::str()` renders some negative results as sign-magnitude (`research/experiments/ternary_substrate_kit/discrepancies/bigint_str_sign_magnitude.json`); `runtime/src/core/canonical_bigint_str.hpp` provides the canonical rendering |
| T81VM | Controlled | DCP / verified deterministic surface for interpreter execution and current supported-platform replay parity; broader VM-adjacent acceleration remains governed by the registry and RFC-0042..RFC-0053 |
| T81Lang | Controlled | Governed non-DCP overall; language spec is stable, but compiler/toolchain-wide deterministic promotion remains partial and evidence-bound |
| Axion Governance Kernel | Controlled | Governed non-DCP; important governance/runtime surface with active evidence, but broader kernel behavior is not automatically a verified deterministic surface |
| Axion OS | Medium | Governed non-DCP / experimental kernel track; significant implementation progress, but whole-system promotion remains evidence-gated and outside the current DCP |
| T81Graph | Medium | Governed non-DCP; useful language/VM surface, but not yet a promoted verified deterministic surface |
| MCP Control Plane and Receipts | Controlled | Governed non-DCP under accepted RFC-00D8, RFC-00D4, RFC-00D6, and RFC-00D9 |
| Experimental | — | Experimental / non-DCP by definition |

Full decomposition: `DRIFT_DECOMPOSITION.md`

---

## Top Risks

| ID | Risk | Severity |
| :--- | :--- | :--- |
| R-05 | Governed non-DCP and draft surfaces could outpace boundary, registry, and evidence updates | Medium |
| R-06 | Documentation and handoff drift could reintroduce maintainer-memory dependence | Medium |
| R-07 | CI portability churn on Windows / ARM64 could keep `main` operationally noisy | Medium |

Full register: `ACTIVE_RISKS.md`

---

## Active Hardening Work

| Item | Owner | Target |
| :--- | :--- | :--- |
| CI-04 — Windows / ARM64 portability churn closure | @t81dev | 2027-01-31 |

Full backlog: `HARDENING_BACKLOG.md`

Recent commit audit: `archive/records/audits/RECENT_COMMIT_AUDIT_2026-03-05.md`

---

## Experimental and Governed Non-DCP (Do Not Overclaim)

Cognitive Tiers · Hanoi VM · Distributed · Trace-JIT · llama.cpp adapter · std.io/sys/async/agent · broad Axion OS runtime claims beyond the current verified registry boundary

Full boundary: `EXTENSION_PROFILE.md`

---

## Next Decision Points

1. **Now** — Confirm green scheduled CI on `main` after PR `#993`
2. **Now** — Keep `main` boring on the current workflow set, with particular attention to Windows, ARM64, and required-context stability
3. **Next** — Close CI-04 once Windows and Linux/ARM64 CI run clean on `main`
4. **Later** — Keep RFC-00D0 narrow; `sdk/python/t81/base81_resolver.py` is the current resolver seed

---

## Cockpit Index

| Question | Document |
| :--- | :--- |
| What is the current status? | `docs/reference/STATUS.md` |
| What is frozen? | `FROZEN_CORE_PROFILE.md` |
| What is drifting? | `DRIFT_DECOMPOSITION.md` |
| What is risky? | `ACTIVE_RISKS.md` |
| What is blocked / being hardened? | `HARDENING_BACKLOG.md` |
| What is experimental / non-DCP? | `EXTENSION_PROFILE.md` |
| What is the review protocol? | `GOVERNANCE_REVIEW_CADENCE.md` |
| What do CI gates look like? | `CI_GATE_STATUS.md` |
| What decisions were made and why? | `DECISION_LOG.md` |
| What does the spec-to-impl matrix say? | `IMPLEMENTATION_MATRIX.md` |
| What is the audit history? | `archive/DETERMINISM_AUDIT_LOG.md` |
| What are the dependency versions? | `archive/DEPENDENCY_HEALTH.md` |
