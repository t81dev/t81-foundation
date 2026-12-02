# Dependency Firewall

This document is the normative structural dependency policy for the `t81-foundation` repository.

## Allowed Dependency Graph

```mermaid
graph TD
  CT[isa/types]
  CI[isa]
  CV[vm]
  KA[kernel/axion]
  RT[vm/tracing]
  RJ[vm/jit]
  EX[experimental/*]
  TOOLS[tools/*]
  PUB[include/t81/**]
  INT[internal/**]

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

## Rules

- `isa/types` has no upward dependencies.
- `isa` may depend only on `isa/types`.
- `vm` may depend only on `isa` and `isa/types`.
- `kernel/axion` may depend on `isa/` and `vm/`.
- Runtime tracing and JIT may depend on `isa/` and `vm/`.
- `experimental/*` may depend on any layer, but `isa/` and `vm/` must not depend on `experimental/*`.
- `tools/*` may depend only on public headers under `include/t81/**`.
- Public headers under `include/t81/**` must not include `internal/**`.
- Relative includes that traverse into `internal/**` from public headers are forbidden.

## Enforcement

The [dependency firewall checker](../../scripts/architecture/check_dependency_firewall.py)
scans C and C++ includes for core-to-experimental, public-to-internal, and
tool-to-private dependencies. The [legacy include checker](../../scripts/architecture/check_legacy_paths.sh)
detects retired C and C++ include paths in active source directories. The
architecture invariants job reports these results in CI as informational checks.

## Enforcement Escalation Plan

- Phase A: Informational (current).
- Phase B: Blocking on PRs.
- Phase C: Blocking on main branch only.
- Phase D: Blocking + required review.
