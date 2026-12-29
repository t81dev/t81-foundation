# Architecture Decision Records

Status: Active index
Last Updated: 2026-12-29

This index lists the numbered ADR files in this directory. It records the
status line already written in each file. It does not accept, supersede, or
renumber a decision. `scripts/governance/check_rfc_lifecycle_hygiene.py`
checks this directory for duplicate ADR numbers.

| ADR | Title | Status in file |
| :--- | :--- | :--- |
| [ADR-0001](ADR-0001-dependency-firewall.md) | Dependency Firewall as Governance Boundary | Accepted |
| [ADR-0002](ADR-0002-deterministic-core-profile.md) | Deterministic Core Profile Product Boundary | Accepted |
| [ADR-0003](ADR-0003-public-api-boundary.md) | Public API Boundary at `include/t81/**` | Accepted |
| [ADR-0004](ADR-0004-determinism-surface-registry.md) | Determinism Surface Registry as Release Gate Artifact | Accepted |
| [ADR-0005](ADR-0005-checked-float-conversion.md) | Additive checked conversion with an explicit numerical profile | Proposed — maintainer approval pending |
| [ADR-0006](ADR-0006-research-commons-discovery.md) | Read-only Research Commons discovery | Proposed implementation for human review (2026-10-27) |
| [ADR-0007](ADR-0007-axion-ai-001-governance-broker.md) | AXION-AI-001 ADR-001 — Isolated Interchangeable AI Workers | Proposed — non-normative candidate for independent review |

Template: [ADR_TEMPLATE.md](ADR_TEMPLATE.md).

## Number check

On 2026-12-29 this directory has one file each for ADR-0001 through ADR-0007.
ADR-0008 is unused here.

Drafts `#790` and `#791`, which titled themselves as ADR-0007 amendments, were
closed on 2026-12-06. The 2026-11-17 PM note in
`docs/ai-context/history/T81_PM_STATUS_2026-11-17.md` had flagged those drafts
for an ADR-0008 renumber. The in-tree ADR-0007 file remains
`ADR-0007-axion-ai-001-governance-broker.md`. `AXION-AI-001` is archived and
inactive, so ADR-0007 stays a non-normative candidate.
