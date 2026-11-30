# Consolidated Review PR Note

**Date:** 2026-11-30
**Base:** upstream `main` at `bea04fd6` (`#914`)
**Scope:** maintainer-review consolidation; no merge, tag, or release publication

This branch consolidates actionable work from PRs `#913`, `#915`, and `#917` on top of `main@bea04fd6`. PR `#914` was already merged upstream and is present in the base.

Included:

- `v2.3.1` package/version metadata and hold reevaluation records from `#913`.
- Local packed-ternary CPU/GPU/Neural Engine probe from `#915`.
- Docs/governance hygiene from `#917`: freeze pins, RFC/ADR indexes, status pointers, stale version references.

Boundaries:

- No `TISC v1.9.0` opcode semantics change.
- No public API symbol or signature change.
- No `SCG-08` Gate 2 authorization, `H01`/10A closure, `F01` adoption, `AXION-AI-001` adoption, or `T81-AIOPT-001` M2 execution authorization.
- No tag or PyPI publication.

Historical banners in `docs/ai-context/` remain dated snapshots. Current-state lines above them identify this consolidated review branch.