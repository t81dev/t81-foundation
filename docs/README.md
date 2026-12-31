# T81 Foundation Documentation

For the overall mission and 2-minute quickstart, start with the [root README](../README.md), [Master Continuity Charter](research/continuity/MASTER_CONTINUITY_CHARTER_v1.0.md), and [hypothesis register](research/continuity/HYPOTHESIS_REGISTER_v1.json).

This directory is the canonical documentation surface below [`spec/`](../spec/README.md) and [`docs/architecture/OVERVIEW.md`](architecture/OVERVIEW.md).

## Start Here

- **[Release v4.1.0](releases/v4.1.0.md)** — Agent ergonomics, governed TernaryOS CLI & contract hardening; `PUBLIC_API_LOCK.json` and Python SDK `t81==4.1.0` (prior [v4.0.0](releases/v4.0.0.md)).
- **[Release v3.0.0](releases/v3.0.0.md)** — Highlights, `30 → 12` directory mapping, 17-tool MCP control plane, Python SDK `t81==3.0.0`, and unchanged governance/research holds.
- **[Migrating from v2.3.x to v3.0.0](how-to/MIGRATION_v2_to_v3.md)** — Exact path, SDK, and CLI/MCP upgrade checklist.
- **[5-Min Agent Sidecar Quickstart](user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md)** — Bootstrap `t81 mcp init`, drive `t81.McpClient` / `t81.AdvisoryProposer`, wire `t81 hook eval`, and verify offline Ed25519 receipt bundles.
- **[OS-Independent Control Plane](architecture/OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md)** — How T81's 3-valued airlock, `CanonFS`, and `RFC-00D4` receipts operate across Linux, macOS, and Windows.
- **[Maintainer Handoff](HANDOFF.md)** — Current maintenance lanes, accepted contracts (`RFC-00D1` v1 accepted), and contributor onboarding.
- **[Contributor Roadmap](ROADMAP.md)** — Active milestones, release history, and research boundaries.
- **[Buildable Next Steps](BUILDABLE_NEXT_STEPS.md)** — Smallest finishable tasks and explicit retired/parked hold classifications.
- **[AI Research Context](ai-context/START_HERE.md)** — Continuity handoff and evidence-classification rules for AI collaborators.

## Canonical Architecture, Governance & Contracts

- [Architecture Overview](architecture/OVERVIEW.md)
- [Stratified AI OS Blueprint (Horizon D — Planned / Design Target, `DEC-004`)](architecture/AI_OS_STRATIFIED_BLUEPRINT.md)
- [Specification Authority Model](governance/SPEC_AUTHORITY_MODEL.md)
- [Freeze Enforcement](governance/FREEZE_ENFORCEMENT.md)
- [Determinism Surface Registry](governance/DETERMINISM_SURFACE_REGISTRY.md)
- [Determinism Threat Model](governance/DETERMINISM_THREAT_MODEL.md)
- [Project Control Center](status/PROJECT_CONTROL_CENTER.md)
- [Drift Decomposition](status/DRIFT_DECOMPOSITION.md)
- [Implementation Matrix](status/IMPLEMENTATION_MATRIX.md)
- [Spec Index](../spec/README.md)

## Documentation Map

### Active Guides & Reference
- [`user-guide/`](user-guide/) — Quickstart, CLI manual, tutorials, and operator guides
- [`developer-guide/`](developer-guide/) — Build instructions, internals, and contributor tooling
- [`explanation/`](explanation/) — Conceptual documentation and operator notes
- [`reference/`](reference/) — Technical references and changelogs

### Architecture, Governance & Status
- [`architecture/`](architecture/) — Architecture overview, ADRs, and design blueprints
- [`governance/`](governance/) — Freeze boundaries, `PUBLIC_API_LOCK.json`, and authority contracts
- [`status/`](status/) — Control center, drift tracking, and implementation matrices
- [`process/`](process/) — RFCs, proposals, policies, and migration notes

### Scientific Research & Protected Historical Records
- [`research/`](research/) — Primary investigations (`H01`–`H08`), negative/positive evidence reports, formal verification, and [`research/continuity/`](research/continuity/) (protected canonical register)
- [`ai-context/`](ai-context/) — Active continuity handoff and immutable dated snapshots under [`ai-context/history/`](ai-context/history/)
- [`releases/`](releases/) — Immutable release notes
- [`records/`](../archive/records/) — Archived audit trails, inventories, and historical snapshots *(do not rewrite)*
- [`site/`](site/) — Static-site build templates and assets
