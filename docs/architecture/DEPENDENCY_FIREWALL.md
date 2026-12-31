# Dependency Firewall

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Dependency Firewall](#dependency-firewall)
  - [Allowed Dependency Graph](#allowed-dependency-graph)
  - [Path Mapping](#path-mapping)
  - [Rules](#rules)
  - [Enforcement](#enforcement)
  - [Resolved Drift (2026-12-29)](#resolved-drift-2026-12-29)
  - [Enforcement Escalation Plan](#enforcement-escalation-plan)

<!-- T81-TOC:END -->


This document is the normative structural dependency policy for the `t81-foundation` repository.

Last Updated: 2026-12-29 (paths remapped to the `v3.0.0` repository layout; the rules themselves are unchanged)

## Allowed Dependency Graph

```mermaid
graph TD
  CT[runtime/isa/types]
  CI[runtime/isa]
  CV[runtime/vm]
  KA[runtime/kernel/axion]
  RT[runtime/vm/tracing]
  RJ[runtime/vm/jit]
  EX[research/experimental/*]
  TOOLS[cli/*]
  PUB[include/t81/**]
  INT[**/internal/**]

  CI --> CT
  CV --> CI
  CV --> CT
  KA --> CT
  KA --> CI
  KA --> CV
  RT --> CT
  RT --> CI
  RT --> CV
  RJ --> CT
  RJ --> CI
  RJ --> CV
  EX --> CT
  EX --> CI
  EX --> CV
  EX --> KA
  EX --> RT
  EX --> RJ

  TOOLS --> PUB

  PUB -.forbidden.-> INT
  CT -.forbidden.-> EX
  CI -.forbidden.-> EX
  CV -.forbidden.-> EX
```

## Path Mapping

The original policy (2026-02-25) used directory names that later reorganizations replaced.

| Original path | Current path |
| :--- | :--- |
| `core/types` | `runtime/isa/types` |
| `core/isa` | `runtime/isa` |
| `core/vm` | `runtime/vm` (excluding `jit/` and `tracing/`) and `runtime/src/vm` |
| `kernel/axion` | `runtime/kernel/axion` |
| `runtime/tracing` | `runtime/vm/tracing` |
| `runtime/jit` | `runtime/vm/jit` |
| `experimental/*` | `research/experimental/*` and `include/t81/experimental/` |
| `tools/*` | `cli/*` |
| `internal/**` | `**/internal/**` under `runtime/` |

## Rules

- `runtime/isa/types` has no upward dependencies.
- `runtime/isa` may depend only on `runtime/isa/types`.
- `runtime/vm` may depend only on `runtime/isa` and `runtime/isa/types`.
- `runtime/kernel/axion` may depend on the core layers (`runtime/isa`, `runtime/vm`).
- `runtime/vm/tracing` and `runtime/vm/jit` may depend on the core layers.
- `research/experimental/*` may depend on any layer, but the core layers must not depend on `research/experimental/*`.
- `cli/*` may depend only on public headers under `include/t81/**`.
- Public headers under `include/t81/**` must not include `**/internal/**`.
- Relative includes that traverse into `**/internal/**` from public headers are forbidden.

## Enforcement

The following scripts enforce this firewall:

- `scripts/architecture/check_dependency_firewall.py`
- `scripts/architecture/check_legacy_paths.sh`

Both scripts must pass before merge for structural changes.

## Resolved Drift (2026-12-29)

Remapping the checker to the current layout exposed seven pre-existing violations. All seven were fixed, and the waiver table remains empty.

- `runtime/vm/internal/vm_support.hpp` now takes `t81::cog::TierStatus` through the public `t81/vm/state.hpp`, which already owns that field.
- The unlinked CSI integration files under `runtime/vm/` were moved to `archive/legacy/legacy_orphans/vm/`. They included CSI headers that no longer exist, and the default VM continues to fault on CSI opcodes.
- `cli/cli/core/main.cpp` no longer has an unused `runtime/vm/internal/memory_segments.hpp` include.
- `cli/cli/core/mcp_server.cpp` and `cli/cli/core/cmd_vm_tisc_ir.cpp` read Dual-Rail counters through the narrow staged header `runtime/src/vm/dualrail_telemetry.hpp`.

Two related couplings fall outside the include rules above. The `t81_core` CMake target compiles sources from `research/experimental/cog/` and `research/experimental/setun/`. The CLI also includes the staged `runtime/src/crypto/`, `runtime/src/provider/`, and `runtime/src/vm/dualrail_telemetry.hpp` headers, which were kept outside `include/t81/` to preserve `PUBLIC_API_LOCK.json`.

## Enforcement Escalation Plan

- Phase A: Informational (current).
- Phase B: Blocking on PRs.
- Phase C: Blocking on main branch only.
- Phase D: Blocking + required review.
