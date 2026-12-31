# Architecture Documentation Standard

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Architecture Documentation Standard](#architecture-documentation-standard)
  - [Purpose](#purpose)
  - [Required Header Fields](#required-header-fields)
  - [Required Sections](#required-sections)
  - [Evidence Rules](#evidence-rules)
  - [Diagram Rules](#diagram-rules)
  - [Authority Reminder](#authority-reminder)

<!-- T81-TOC:END -->


Status: Active  
Last Updated: 2026-12-29

## Purpose

Define mandatory structure and quality gates for files under `docs/architecture/`.

## Required Header Fields

Each architecture file should include:

- `Status`
- `Last Verified (UTC)` or `Last Updated`
- `Maturity` using: `Frozen`, `Stable`, `Experimental`, `Stubbed`, `Planned / Design Target`

## Required Sections

1. Purpose / scope
2. Implemented vs experimental boundary
3. Key invariants
4. Failure modes (or risk/fault surfaces)
5. `Indeterminate` section for unknown or not-yet-verified areas
6. `Evidence` section (code/spec/governance paths)
7. `Acceptance Criteria` checklist

## Evidence Rules

- Every non-trivial claim must map to at least one source in `Evidence`.
- If evidence is insufficient, mark the claim `Indeterminate` instead of inferring.
- Prefer stable path references over line-specific references unless actively verified in-session.
- Use the current repository layout described in [`PROJECT_STRUCTURE.md`](../../PROJECT_STRUCTURE.md).

## Diagram Rules

- Mermaid only (GitHub-renderable).
- Use one primary system view plus optional detailed flow.
- Mark optional/experimental paths with dashed edges where relevant.
- Keep each embedded diagram identical to its source file under `diagrams/`.

## Authority Reminder

All architecture docs must preserve authority order:

`/spec` > `docs/architecture/OVERVIEW.md` > `/docs` > `/docs/book`
