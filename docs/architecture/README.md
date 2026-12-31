# Architecture documentation index

Status: Active
Last Updated: 2026-12-30

## Purpose

High-level architecture overview, dependency firewall policy, layer specifications,
control-plane boundaries, and ADR system.

## Scope

This README is a navigation aid for this directory. It does not change
specification authority, freeze boundaries, or determinism claim scope.
`origin/main` at `v4.1.0` (`c732adb81`+) holds `TISC v1.9.0`, `PUBLIC_API_LOCK.json` `4.1.0`,
and `SUBSTRATE_CONTRACTS.json` `4.1.0`. Tag `v4.1.0` points at `c732adb81` (prior `v4.0.0` at `d9d27885`).
PyPI serves `t81==4.1.0`.
`#925` (`fc1c8800b`) remains the Sprints 1–3 VM/MCP/codegen merge referenced
in the layer files below.

## Navigation

- [OVERVIEW.md](./OVERVIEW.md) — Canonical implemented architecture snapshot and four-plane alignment
- [SUBSTRATE_ECOSYSTEM_BOUNDARY.md](./SUBSTRATE_ECOSYSTEM_BOUNDARY.md) — `v4.0.0` bedrock versus external-repository boundary (`t81>=4.0.0,<5.0.0`)
- [OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md](./OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md) — Settled 3-layer OS-independent control-plane & Second-Frontier (cost-to-outcome) architecture (2026-12-29)
- [AI_OS_STRATIFIED_BLUEPRINT.md](./AI_OS_STRATIFIED_BLUEPRINT.md) — Stratified Neural-Symbolic AI OS Blueprint (*Planned / Design Target — Horizon D*)
- [T81_ARCHITECTURE_REPORT.md](./T81_ARCHITECTURE_REPORT.md) — Full architectural narrative aligned with `v4.0.0`
- [ARCHITECTURE_DOC_STANDARD.md](./ARCHITECTURE_DOC_STANDARD.md)
- [DEPENDENCY_FIREWALL.md](./DEPENDENCY_FIREWALL.md)
- [system_map.yaml](./system_map.yaml)
- [layers/README.md](./layers/README.md)
- [layers/data-types.md](./layers/data-types.md)
- [layers/tisc-isa.md](./layers/tisc-isa.md)
- [layers/t81lang.md](./layers/t81lang.md)
- [layers/vm.md](./layers/vm.md)
- [layers/axion.md](./layers/axion.md)
- [layers/canonfs.md](./layers/canonfs.md)
- [layers/mcp-control-plane.md](./layers/mcp-control-plane.md)
- [layers/python-sdk.md](./layers/python-sdk.md)
- [layers/experimental-tiers.md](./layers/experimental-tiers.md)
- [cross-cutting/README.md](./cross-cutting/README.md)
- [cross-cutting/determinism.md](./cross-cutting/determinism.md)
- [cross-cutting/governance-axion.md](./cross-cutting/governance-axion.md)
- [cross-cutting/execution-model.md](./cross-cutting/execution-model.md)
- [cross-cutting/capability-boundaries.md](./cross-cutting/capability-boundaries.md)
- [diagrams/README.md](./diagrams/README.md)
- [adr/README.md](./adr/README.md) — numbered ADR index (ADR-0001–ADR-0007; ADR-0008 unused on `main`)

## Active Proposals & Coexistence Architecture (Experimental / Draft)

- [RFC-00D4-PQC-crypto-agility-addendum.md](../research/proposals/RFC-00D4-PQC-crypto-agility-addendum.md) — Crypto-agility signature envelope (`t81.sig-envelope.v1`) & hybrid NIST PQC (`FIPS 205 SLH-DSA` / `FIPS 204 ML-DSA`) migration plan (Draft, 2026-12-06)
- [TERNARYOS_BOOT_TO_RECEIPT_CONTRACT_v0.1.md](../research/proposals/TERNARYOS_BOOT_TO_RECEIPT_CONTRACT_v0.1.md)
- [TERNARYOS_ARCHITECTURE_v0.2.md](../research/proposals/TERNARYOS_ARCHITECTURE_v0.2.md)
- [TERNARYOS_MULTI_AGENT_CAPABILITY_BUDGET_v0.2.md](../research/proposals/TERNARYOS_MULTI_AGENT_CAPABILITY_BUDGET_v0.2.md)
- [T81_RESEARCH_STATUS_2026-11-23_BY_AI_FOR_AI_COEXISTENCE.md](../ai-context/history/T81_RESEARCH_STATUS_2026-11-23_BY_AI_FOR_AI_COEXISTENCE.md)
- [T81_RESEARCH_STATUS_2026-11-30_SELF_HOSTING_SPRINTS_1_3.md](../ai-context/history/T81_RESEARCH_STATUS_2026-11-30_SELF_HOSTING_SPRINTS_1_3.md) — `origin/main` (`356a3678c`) vs `cursor/self-hosting-ternary-ai` Sprints 1–3 snapshot (pre-#925; merged as `fc1c8800b`)

## Historical Records

- [ai-opcode-phase1-conformance.md](./ai-opcode-phase1-conformance.md) — Phase 1 AI opcode conformance record (2026-03-15); immutable without an RFC amendment
- [diagnostics/ARCH_ENG_002_DIAGNOSTIC_REPORT.md](./diagnostics/ARCH_ENG_002_DIAGNOSTIC_REPORT.md) — November 2026 architecture diagnostic
- [visualization/ARCHITECTURE_VISUALIZATION_REPORT.md](./visualization/ARCHITECTURE_VISUALIZATION_REPORT.md) — v4.1.0 architecture model pinned to `c732adb81` (2026-12-30); interactive dashboard at `visualization/index.html`

Archived under `archive/records/archive/architecture/`:

- DOCS_IA_MIGRATION_MAP.md
- REPO_RESTRUCTURE_MASTERPLAN.md
- RESTRUCTURE_PHASE1_PREFLIGHT.md
- RESTRUCTURE_COMPLETION_CHECKLIST.md

## Versioning Statement

Operational index only. Authority hierarchy remains:
`/spec` > `docs/architecture/OVERVIEW.md` > `/docs` > `/docs/book`.
