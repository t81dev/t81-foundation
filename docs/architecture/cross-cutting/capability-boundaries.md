# Cross-Cutting: Capability Boundaries (DCP vs Non-DCP)

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Cross-Cutting: Capability Boundaries (DCP vs Non-DCP)](#cross-cutting-capability-boundaries-dcp-vs-non-dcp)
  - [Purpose](#purpose)
  - [Boundary Matrix](#boundary-matrix)
  - [Capability Graph](#capability-graph)
  - [CanonFS Capability Notes](#canonfs-capability-notes)
  - [Agent Capability Notes](#agent-capability-notes)
  - [Indeterminate](#indeterminate)
  - [Evidence](#evidence)

<!-- T81-TOC:END -->


Status: Active  
Last Verified (UTC): 2026-12-29

> **Architecture File Style Guide**
> - Terminology mapping: "DCP boundary" -> `docs/process/product/DETERMINISTIC_CORE_PROFILE.md`; "determinism status" -> `docs/governance/DETERMINISM_SURFACE_REGISTRY.md`; "CanonFS capability bits" -> `include/t81/canonfs/canon_types.hpp`.
> - Link style: repo-relative markdown links to concrete files only.
> - Diagram conventions: GitHub-renderable Mermaid only.
> - Maturity labels: `Frozen`, `Stable`, `Experimental`, `Stubbed`.

## Purpose

Summarize product/governance capability boundaries so architectural claims stay within verified surfaces.

## Boundary Matrix

| Surface | Boundary class | Claim level |
| :--- | :--- | :--- |
| Core types + ISA + VM interpreter (`canonical_fixed_authoritative()`) | DCP-included | Verified/Freeze-governed deterministic claims |
| Canonical serialization, `CanonFS` hash checks, and CI determinism gates | DCP-included | Verified/bounded by registry status |
| Axion policy, MCP control plane (`RFC-00D8`), Ed25519 receipts (`RFC-00D4`), capability elevation (`RFC-00D9`) | Governed non-DCP | Stable bounded surfaces; public contracts locked in `SUBSTRATE_CONTRACTS.json` `4.0.0` |
| Trace-JIT (`runtime/vm/jit/`), non-canonical host-float transformer fast paths (merged via #925), experimental tiers, hanoi, distributed | Non-DCP default | Experimental/reserved; no production deterministic guarantee |
| Broader runtime/perf/network timing | Out of determinism scope | Explicitly non-guaranteed |

## Capability Graph

```mermaid
flowchart LR
    DCP[DCP Boundary]
    REG[Determinism Registry Status]
    REL[Release Discipline]
    EXP[Experimental Surfaces]

    DCP --> REL
    REG --> DCP
    EXP -. requires explicit promotion .-> DCP
```
Diagram source: [`../diagrams/capability-boundaries.mmd`](../diagrams/capability-boundaries.mmd)

## CanonFS Capability Notes

- CanonFS capability permissions are explicit bitmasks (`CANON_PERM_READ`, `CANON_PERM_WRITE`, etc.) in canonical types.
- Hook-driven deny paths can reject operations deterministically.
- These controls do not automatically imply full-system sandbox guarantees beyond documented boundaries.

## Agent Capability Notes

- MCP file tools are confined to the `--root` directories.
- `RFC-00D9` capability elevation grants are scoped, budgeted, expiring, and revocable through `t81 receipt grant-elevation`, `verify-elevation`, and `revoke-elevation`.

## Indeterminate

- This document does not establish new promotion criteria beyond current governance docs.
- It does not classify every future extension path.

## Evidence

- [`docs/process/product/DETERMINISTIC_CORE_PROFILE.md`](../../process/product/DETERMINISTIC_CORE_PROFILE.md)
- [`docs/governance/DETERMINISM_SURFACE_REGISTRY.md`](../../governance/DETERMINISM_SURFACE_REGISTRY.md)
- [`docs/process/product/RELEASE_DISCIPLINE.md`](../../process/product/RELEASE_DISCIPLINE.md)
- [`include/t81/canonfs/canon_types.hpp`](../../../include/t81/canonfs/canon_types.hpp)
- [`spec/rfcs/RFC-00D9-receipt-backed-capability-elevation.md`](../../../spec/rfcs/RFC-00D9-receipt-backed-capability-elevation.md)
- [`docs/governance/SUBSTRATE_CONTRACTS.json`](../../governance/SUBSTRATE_CONTRACTS.json)
