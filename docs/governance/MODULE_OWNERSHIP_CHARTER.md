# Module Ownership Charter

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Module Ownership Charter](#module-ownership-charter)
  - [Purpose](#purpose)
  - [Scope](#scope)
  - [Definitions](#definitions)
  - [Module Taxonomy (Authoritative)](#module-taxonomy-authoritative)
  - [Ownership Model](#ownership-model)
  - [Freeze Escalation Rules](#freeze-escalation-rules)
  - [Cross-References](#cross-references)
  - [Versioning Statement](#versioning-statement)

<!-- T81-TOC:END -->


Status: Active
Version: 1.0.0
Owner: Governance
Last Updated: 2026-12-29

> Path update (2026-12-29): module paths now follow the `v3.0.0` repository layout. Freeze classes are unchanged. `runtime/vm/tracing/` and `runtime/vm/jit/` keep their own classes inside `runtime/vm/`, and `runtime/isa/types/` keeps its own row inside `runtime/isa/`.

## Purpose

Define module ownership, approval thresholds, and freeze-escalation requirements
for architecture, determinism, and public API changes.

## Scope

This charter applies to:

- `runtime/isa/types/`
- `runtime/isa/`
- `runtime/vm/`
- `runtime/kernel/axion/`
- `runtime/vm/tracing/`
- `runtime/vm/jit/`
- `research/experimental/*`
- `cli/*`
- `include/t81/**` (public API surface)

## Definitions

- Primary owner: Maintainer accountable for change review and boundary integrity.
- Frozen module: Module constrained by freeze policy and deterministic-core rules.
- Freeze exception: Explicitly labeled change request that proposes boundary-impacting
  modification.

## Module Taxonomy (Authoritative)

| Module | Path | Freeze Class |
| --- | --- | --- |
| Core Data Types | `runtime/isa/types/` | Frozen |
| TISC ISA | `runtime/isa/` | Frozen |
| T81VM | `runtime/vm/` | Frozen (for DCP-covered semantics) |
| Axion Governance Kernel | `runtime/kernel/axion/` | Controlled / Partial |
| Runtime Tracing | `runtime/vm/tracing/` | Controlled |
| Runtime JIT | `runtime/vm/jit/` | Experimental / Non-DCP unless promoted |
| Experimental Surfaces | `research/experimental/*` | Experimental |
| Tooling Utilities | `cli/*` | Controlled |
| Public API Surface | `include/t81/**` | Frozen for compatibility discipline |

## Ownership Model

1. Every module must have at least one primary owner in `CODEOWNERS`.
2. Frozen modules require two approvals for:
   - spec change
   - determinism change
   - public API modification
3. Experimental modules require one owner approval.
4. Ownership assignments do not supersede authority ordering:
   `/spec` > `docs/architecture/OVERVIEW.md` > `/docs` > `/docs/book`.

## Freeze Escalation Rules

The following change classes require escalation:

- TISC ISA changes (`runtime/isa/`, relevant `/spec` surfaces)
- Core Data Type changes (`runtime/isa/types/`, canonical encoding/semantics)
- Deterministic Core Profile surface changes

Mandatory controls:

1. ADR entry under `docs/architecture/adr/`
2. Determinism registry update in
   `docs/governance/DETERMINISM_SURFACE_REGISTRY.md`
3. Explicit PR label: `freeze-exception`
4. Two reviewer approvals

## Cross-References

- `docs/governance/SPEC_AUTHORITY_MODEL.md`
- `docs/governance/FREEZE_ENFORCEMENT.md`
- `docs/governance/DETERMINISM_SURFACE_REGISTRY.md`
- `docs/governance/DETERMINISM_THREAT_MODEL.md`
- `docs/process/product/DETERMINISTIC_CORE_PROFILE.md`

## Versioning Statement

This charter is versioned as governance policy. Any normative tightening follows
MINOR/PATCH governance updates; boundary-loosening requires documented
justification and explicit review in an ADR.
