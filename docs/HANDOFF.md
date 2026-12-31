# T81 Handoff

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 Handoff](#t81-handoff)
  - [T81 in one paragraph](#t81-in-one-paragraph)
  - [What is real today](#what-is-real-today)
  - [What is still draft or in motion](#what-is-still-draft-or-in-motion)
  - [What should not be casually rewritten](#what-should-not-be-casually-rewritten)
  - [What can be simplified](#what-can-be-simplified)
  - [Architectural priorities](#architectural-priorities)
  - [Current phase](#current-phase)
  - [Proposal filter](#proposal-filter)
  - [Current best entry points](#current-best-entry-points)
  - [If you only have 30 minutes](#if-you-only-have-30-minutes)
  - [Highest-leverage next tasks](#highest-leverage-next-tasks)
  - [Suggested owner mindset](#suggested-owner-mindset)
  - [Good first contribution shape](#good-first-contribution-shape)
  - [Research evidence update — 2026-10-25](#research-evidence-update-—-2026-10-25)

<!-- T81-TOC:END -->


The [current research overview](../README.md) and [Master Continuity Charter](research/continuity/MASTER_CONTINUITY_CHARTER_v1.0.md) frame the program. This handoff describes supporting runtime maintenance, not a comparative architecture verdict or a replacement for canonical H01–H08. See the [alignment audit](research/ROOT_DOCUMENTATION_ALIGNMENT_AUDIT.md).

This document is the shortest practical handoff for a new maintainer or serious contributor.

**Last Updated:** 2026-12-30. Prepared for release [`v4.1.0`](releases/v4.1.0.md) (prior tag [`v4.0.0`](releases/v4.0.0.md)); see [STATUS.md](reference/STATUS.md) for the operational snapshot and active holds. `origin/main` is `56ec261d6` after PR `#997`.

## T81 in one paragraph

T81 is an experimental computing architecture and systems research platform investigating alternative representations and governed computation. Its deterministic VM/runtime, CanonFS artifact identity, and Axion policy mechanisms are research instruments with surface-specific evidence. The project also includes an in-progress guest OS and bare-metal kernel direction, but the clearest usable value today is: governed execution, a policy-gated MCP control plane for agents, signed receipts, reproducible traces, content-addressed artifacts, a small bounded AI OS-object family, and a spec-first architecture that treats determinism as a system property rather than a best-effort runtime flag.

## What is real today

- Deterministic VM/runtime with cross-platform reproducibility gates
- Axion policy engine with fail-closed behavior and audit surfaces
- CanonFS immutable object storage and provenance-oriented workflows
- Native C++ MCP control plane with 17 tools (`t81 mcp init`/`serve`), compact framing under accepted RFC-00D8, and the `t81 hook eval` PreToolUse bridge
- Ed25519-sealed receipts under RFC-00D4 and RFC-00D6, with `t81 receipt inspect`, `diff`, `approve`, `reject`, `export`, and `verify-packet`
- Python SDK `t81==4.1.0` under `sdk/python/t81/`, including `McpClient`
- Working CLI, install path, Docker path, and QEMU demos
- Large accepted RFC corpus with active CI enforcement
- CanonFS foreign file system interchange under the accepted RFC-00D1 v1 contract:
  - import/export CLI
  - core interchange module
  - schema artifacts
  - validation tooling
  - basic policy-profile support
  - accepted v1 contract:
    `t81.canonfs-import.v1`, `t81.canonfs-export.v1`,
    `t81.canonfs-import-provenance.v1`,
    `t81.canonfs-export-provenance.v1`,
    `t81.canonfs-interchange-manifest.v1`,
    explicit interchange error `reason` / `kind` / `code`,
    explicit `provenance_schema` / `manifest_schema` result fields,
    `host-file` / `host-directory`, the current policy-profile names,
    and the frozen fixture set under
    `examples/storage-and-canonfs/canonfs-interchange/v1/`

## What is still draft or in motion

- RFC-00D0: base-81-aware TCP/IP stack
- RFC-00D1: CanonFS foreign file system interchange v1 JSON contract is now **accepted** (2026-12-06) with four settled v1 boundaries: RFC-scoped schema paths stay canonical for v1, CLI text output is non-contractual, symlinks stay out-of-v1 (`symlink_not_supported`), and the four built-in profiles + conjunctive policy files are frozen; archive/bundle export and live-sync remain deferred to future RFCs
- RFC-00D2: DAIOS target architecture and sequencing is now documented as a
  draft architecture note; use it to place future work in the right layer, not
  to justify widening current implementation scope
- when changing the accepted RFC-00D1 v1 contract, review it against:
  [docs/reference/RFC_00D1_CONTRACT_REVIEW_CHECKLIST.md](reference/RFC_00D1_CONTRACT_REVIEW_CHECKLIST.md)
- Broader bare-metal / TernaryOS ambitions are real but not yet the easiest public adoption path
- Related ternary acceleration efforts such as `t81dev/ternary-fabric` should
  currently be treated as parallel tracks, not as part of T81's stable
  runtime/build-against surface
- Some repo narratives still over-emphasize the long-horizon OS story relative to the current runtime value

## What should not be casually rewritten

- Deterministic execution invariants
- Canonical serialization and hash identity behavior
- Axion fail-closed and pre-side-effect enforcement posture
- Accepted RFC contract language in `spec/rfcs/`
- Public API boundaries under `include/t81/` (`PUBLIC_API_LOCK.json` `v4.1.0`) and frozen TISC v1.9.0 without explicit compatibility review
- The MCP envelope contract (RFC-00D8) and receipt formats (RFC-00D4, RFC-00D6, RFC-00D9)

## What can be simplified

- Documentation sprawl and overlapping roadmap/status narratives
- Contributor entry points
- Internal duplication where CLI-only logic can move into reusable core modules
- Public framing that currently mixes runtime, OS, kernel, and future hardware stories too early

## Architectural priorities

When in doubt, prefer these in order:

1. Preserve determinism and evidence quality.
2. Preserve policy-before-side-effect behavior.
3. Preserve CanonFS object and provenance integrity.
4. Narrow and harden working surfaces before expanding scope.
5. Keep draft work explicitly draft until the boundary is truly stable.

## Current phase

Since `v4.0.0`, this repository holds the substrate: the runtime, CLI, MCP control plane, receipts, and Python SDK. IDE plugins, CI actions, orchestrators, and dashboards belong in separate repositories, as described in [SUBSTRATE_ECOSYSTEM_BOUNDARY.md](architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md).

The bounded AI OS-object family is now a protected subsystem, not an exploratory
lane. Treat `assess-fixed`, `route-fixed`, and `classify-fixed` as the current
reference family and prefer stability, guardrails, portability, and claim
accuracy over adding a fourth composition.

The current stable baseline freeze document for that family is:

- [docs/reference/STABLE_BASELINE_CONTRACT.md](reference/STABLE_BASELINE_CONTRACT.md)

## Proposal filter

Before starting a new lane, run it through RFC-00D2:

1. Which DAIOS target layer does this strengthen?
2. Is that layer materially real today or still planned?
3. Does this strengthen a current proof surface, or skip ahead into a broader layer?
4. Does it preserve determinism, policy-before-side-effects, and immutable provenance?

If those answers are weak, narrow the work before building it.

## Current best entry points

- Public overview: [README.md](../README.md)
- Current status: [docs/reference/STATUS.md](reference/STATUS.md)
- Architecture: [docs/architecture/OVERVIEW.md](architecture/OVERVIEW.md)
- Agent sidecar quickstart: [docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md](user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md)
- RFC catalog: [spec/rfcs/index.md](../spec/rfcs/index.md)
- Documentation index: [docs/README.md](README.md)
- Contributing guide: [CONTRIBUTING.md](../CONTRIBUTING.md)
- Buildable next tasks: [docs/BUILDABLE_NEXT_STEPS.md](BUILDABLE_NEXT_STEPS.md)
- Contributor-facing roadmap: [docs/ROADMAP.md](ROADMAP.md)
- DAIOS target architecture:
  [spec/rfcs/RFC-00D2-daios-target-architecture-and-sequencing.md](../spec/rfcs/RFC-00D2-daios-target-architecture-and-sequencing.md)
- Bounded family status: [docs/status/BOUNDED_AI_OS_OBJECT_FAMILY_STATUS.md](status/BOUNDED_AI_OS_OBJECT_FAMILY_STATUS.md)
- AI CLI reality check (archived snapshot): [docs/status/archive/AI_CLI_IMPLEMENTATION_MATRIX.md](status/archive/AI_CLI_IMPLEMENTATION_MATRIX.md)
- Strategic convergence note (archived):
  [docs/status/archive/TERNARY_FABRIC_STRATEGIC_CONVERGENCE_NOTE.md](status/archive/TERNARY_FABRIC_STRATEGIC_CONVERGENCE_NOTE.md)

The short version:

- `Now`: RFC-00D1 interchange hardening, MCP and receipt stability, and CI/portability boringness
- `Next`: runtime-first docs cleanup and keeping docs aligned with the accepted contracts
- `Later`: RFC-00D0 resolver prototype, kept narrow

## If you only have 30 minutes

1. Read [README.md](../README.md) through `Choose your path`.
2. Skim [docs/BUILDABLE_NEXT_STEPS.md](BUILDABLE_NEXT_STEPS.md) and pick one lane.
3. Read the matching RFC before touching code.
4. Run the narrowest local verification for that lane before changing anything broad.

## Highest-leverage next tasks

1. Keep contributor/demo paths boring across Linux and macOS.
2. Finish making the public story match the actual usable runtime.
3. Continue reducing CLI-local logic in favor of reusable core modules.
4. Promote one or two narrow draft surfaces from “interesting” to “obviously finishable.”
5. Tighten the line between accepted, draft, and experimental surfaces in docs and code.

## Suggested owner mindset

Treat T81 as a serious research-grade runtime that needs product discipline, not as a greenfield invention project. The main risk is no longer “lack of architecture.” The main risk is that the architecture stays easier to admire than to extend.

## Good first contribution shape

- pick a narrow lane with an existing RFC and tests
- avoid repo-wide refactors on first contact
- keep determinism, policy, and CanonFS integrity ahead of convenience
- prefer making one draft surface clearer over adding a new subsystem


## Research evidence update — 2026-10-25

H04-R02's original universal negative inference is superseded by the
[independent audit and conditional results](../research/experiments/h04_r02_adaptive_representation/RESULTS.md).
The research packet distinguishes model costs, actual codec byte counts, and
unmeasured execution/device performance. H04 remains open; canonical H01–H08 and
the runtime/CanonFS/Axion contracts are unchanged. The append-only research
[session handoff](research/continuity/SESSION_HANDOFF.md) records source pins,
verified corrections and the next bounded experiment.
