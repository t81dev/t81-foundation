# Plane 2 Security Monitor — Promotion Charter (Draft)

**Status:** Draft charter — **not authorized for promotion**  
**Date:** 2026-12-11  
**Role:** `security_monitor` (Horizon D / `DEC-004`)

## Intent

Allow a trajectory advisor to **tighten** an Axion trit toward `0` or `-1`. Never relax a `-1`. Never write CanonFS, `axion_root.apl`, or enclave state.

## Hard requirements before any `promoted: true`

1. Resident RSS of the helper weights + scratch `< 100 MB` on an `8 GB` host.
2. Compiled deterministic fallback always available (`score_tool_trajectory` or Axion-only).
3. Meet semantics: `executed = min(axion_trit, advisory_trit)`.
4. Bit-exact `State A → State C` when the helper abstains or fails.
5. `t81.eval_compare` report against the static Axion control on a fixed fixture set.
6. Explicit human authorization recorded outside this draft.

## Current repository state

`sdk/python/t81/plane2.py` implements `score_tool_trajectory` and `security_monitor_candidate` with `promoted: false` and `commit_authority: false`. This charter does **not** authorize flipping those flags.
