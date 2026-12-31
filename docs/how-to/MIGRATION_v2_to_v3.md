# Migrating from `v2.3.x` to `v3.0.0`

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Migrating from `v2.3.x` to `v3.0.0`](#migrating-from-`v23x`-to-`v300`)
  - [1. Public C++ Headers (`include/t81/**`) — No Breaking Path Changes](#1-public-c++-headers-`includet81**`-—-no-breaking-path-changes)
  - [2. Python SDK (`t81==3.0.0`)](#2-python-sdk-`t81==300`)
  - [3. Repository Directory Mapping (`30 → 12` Primary Directories)](#3-repository-directory-mapping-`30-→-12`-primary-directories)
  - [4. `/docs` Directory Consolidation](#4-`docs`-directory-consolidation)
  - [5. CLI & MCP Additions](#5-cli-&-mcp-additions)

<!-- T81-TOC:END -->


This guide summarizes the path and packaging changes introduced in **T81 Foundation `v3.0.0`** (`db5683ca`) for C++ consumers, Python SDK users, and repository contributors.

## 1. Public C++ Headers (`include/t81/**`) — No Breaking Path Changes
- The public C++ header tree under `include/t81/**/*.hpp` **did not move**.
- `docs/governance/PUBLIC_API_LOCK.json` and `include/t81/config.hpp` were updated to `3.0.0` with no breaking header renames.
- Existing `#include "t81/..."` directives continue to work unchanged.

## 2. Python SDK (`t81==3.0.0`)
- Upgrade via `pip install t81==3.0.0`.
- Source path moved from `ffi/python/t81/` → `sdk/python/t81/`.
- New top-level exports in `t81`:
  - `t81.McpClient` — pure-Python client for the 17-tool native C++ MCP server
  - `t81.AdvisoryProposer` — `DEC-004` Plane 2 helper enforcing `stochastic → hybrid` transitions with preflight short-circuit and deterministic fallback
  - `t81.eval_compare` (`DifficultyRouter`, `compare_providers`) and draft `t81.crypto_agility`

## 3. Repository Directory Mapping (`30 → 12` Primary Directories)

| Previous Path (`v2.3.1`) | Current Path (`v3.0.0`) |
| --- | --- |
| `include/` | `include/` *(unchanged)* |
| `vm/`, `kernel/`, `fs/`, `isa/`, `codec/`, `crypto/`, `lang/`, `drivers/`, `inference/`, `src/` | `runtime/` |
| `tools/` | `cli/` |
| `ffi/` | `sdk/` |
| `contracts/` | `spec/contracts/` |
| `experiments/`, `benchmarks/`, `experimental/`, `ternaryos/` | `research/` |
| `legacy/`, `docs/records/` | `archive/legacy/`, `archive/records/` |
| `install.sh`, `install.ps1` | `scripts/install/` |
| `CMakeDoxyfile.in` | `cmake/CMakeDoxyfile.in` |

## 4. `/docs` Directory Consolidation
Orphan subdirectories under `docs/` were consolidated into canonical homes:
- `docs/tutorials/`, `docs/deployment/` → `docs/user-guide/`
- `docs/runbooks/`, `docs/migration/` → `docs/how-to/`
- `docs/contracts/`, `docs/standards/`, `docs/rfcs/` → `docs/reference/`
- `docs/policies/` → `docs/governance/policies/`
- `docs/reports/`, `docs/benchmarks/` → `docs/status/`
- `docs/experiments/`, `docs/notebooks/` → `docs/research/`
- `docs/planning/`, `docs/roadmap/`, `docs/ecosystem/`, `docs/product/`, plus historical root strategy docs → `docs/process/`

## 5. CLI & MCP Additions
- Run `t81 mcp init --root .` to scaffold `axion_root.apl` and workspace metadata.
- Use `t81.policy_preflight` for read-only path + command dry-runs and `t81.receipt_inspect` for filtered read-only ledger queries.
- Use `t81 hook eval --policy axion_root.apl --root . --json` for Claude Code / Cursor `PreToolUse` gating (exit `0` = Allow, exit `2` = Defer/Deny).
- Use `t81 receipt diff --quarantine <ref> --root .` to review `trit=0` quarantined proposals before `t81 receipt approve` / `reject`.
