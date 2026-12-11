# T81 Foundation – Current Status

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 Foundation – Current Status](#t81-foundation-–-current-status)
  - [1. Snapshot](#1-snapshot)
  - [2. Component Maturity](#2-component-maturity)
  - [3. Cognitive Tier Status](#3-cognitive-tier-status)
  - [4. Supported Toolchains](#4-supported-toolchains)
  - [5. Validation Ritual](#5-validation-ritual)
  - [6. Source-of-Truth Links](#6-source-of-truth-links)

<!-- T81-TOC:END -->


> **Source of Truth:** This document defines the **current operational state** of the project (what is true today). For future plans, see [../process/roadmaps-plans/ROADMAP.md](../process/roadmaps-plans/ROADMAP.md). For version history, see [CHANGELOG.md](CHANGELOG.md).

**Last Updated:** 2026-11-30
**Status:** Active development (governance-controlled core with mixed maturity; `v2.3.1` packages the `#905` outsider proof into the Python wheel and adds the MCP airlock hardening and Receipt & Airlock Inspector (PR `#927`), `v2.3.0` remains the prior PyPI release, `H07` closed as `PARTIALLY SUPPORTED (REGIME-BOUNDED)` in `#906`, and `RFC-00D4` offline + MCP-to-MCP two-agent handoff verified in `#908`/`#910`)

## 1. Snapshot

- Core stack is implemented and operational across balanced-ternary numerics, T81Lang frontend, frozen TISC `v1.9.0` serialization (`RFC-00D6` accepted), `T81VM` interpreter (with Dual-Rail `(P, N)` NEON/AVX2 `TMatMul`, `SBDR1T2D` caching, Apple Metal `R3` dispatch, and 2B BitNet chunked streaming), fail-closed Axion policy enforcement, CanonFS content-addressed storage (`RFC-00D1` v1 seed), native C++23 RFC 8032/Wycheproof Ed25519 receipt sealing (`RFC-00D4` accepted, `t81 receipt export`, plus draft two-agent handoff companion profile), a 15-tool native C++ MCP + `DPE` transactional control plane (`t81 mcp serve`, KEV/advisory fail-closed gating, Three-Plane `ERR_PLANE_BYPASS_DENIED`, TLA+ `DpeBatchCommit` & `PlaneTransitionInvariant`), and the `t81==2.3.1` Python M3 SDK (`CPython 3.9–3.14`).
- C++23 is the default build language mode; C++20 remains a compatibility lane.
- At the 2026-11-29 `#912` observation, `main` was `8c49c6b8`. GitHub check-runs on that commit: 40 success, 3 skipped experimental jobs, 0 failure. Observed at `a4df968a` on 2026-11-30, after `#913`, where `PUBLIC_API_LOCK.json` is `2.3.1`.
- Open pull requests observed 2026-11-29 (America/New_York) with `gh pr list --state open`: governance-held drafts `#789`–`#791` (`AXION-AI-001`) and `#913`, `#914`, `#915`, `#916`. `F01-HOST-BOLQ-v1` (`#804`–`#814`) is preserved under permanent Git archive tags, and 16 unique historical research reports (`#573`–`#803`) are archived under `docs/research/archive/`.
- Determinism guarantees are strictly registry-bounded ([`DETERMINISM_SURFACE_REGISTRY.md`](../governance/DETERMINISM_SURFACE_REGISTRY.md)) and must not be overclaimed outside verified DCP surfaces.

## 2. Component Maturity

| Component | Maturity | Spec Version | Test Coverage | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Core Data Types** | Frozen (DCP Verified) | `spec/t81-data-types.md` | High | `PUBLIC_API_LOCK.json` `v2.3.1`; bit-exact canonical encoding and soft-float rounding (`RFC-0030`). |
| **TISC ISA** | Frozen (DCP Verified) | `v1.9.0-Stable` | High | `174` frozen core opcodes (`0–173`), `209` registry entries, `244` named C++ header entries (`0–220`, `224–246`). See `spec/tisc-spec.md §6.3` and accepted `RFC-00D6` (Section 10 maintainer authorization pending for any future profile expansion). |
| **T81VM** | Stable (Interpreter DCP Verified) | `spec/t81vm-spec.md` | High | Interpreter path is DCP Verified; includes NEON/AVX2 Dual-Rail `(P, N)` `TMatMul` with block-zero skip and lazy `SBDR1T2D` `CanonDualRailRhsCache` (`t81_dualrail_sbdr_vm_test`). Broad AI/accelerator determinism remains governed non-DCP. |
| **T81Lang** | Stable (Governed non-DCP) | `spec/t81lang-spec.md` | High | Matches `MATURITY_CANONICAL_STATUS.json`; fixture-based bytecode reproducibility verified via `t81lang_repro_gate.py`. |
| **Axion Governance** | Stable (Bounded, Governed non-DCP) | `spec/axion-kernel.md` | High | Fail-closed `AxionVerdict::Deny` default; immutable `axion_root.apl` enforcement; wired into `AgentInvoke`, `TLoadHash`, `WeightsLoad`, and MCP commit paths. |
| **CanonFS** | Stable (Bounded, Governed non-DCP) | `RFC-0054` (accepted) / `RFC-00D1` (v1 seed) | High | Content-addressed `h1-` hex persistent store + `t81 canonfs import/export` with v1 JSON schemas and negative-path fail-closed export guarantees. Content identity does not establish provenance truth. |
| **Native C++ MCP Server** | Stable (Bounded, Governed non-DCP) | `RFC-00D8` / `TERNARYOS_ARCHITECTURE_v0.2.md` | High | `15` JSON-RPC 2.0 tools, `ScopedJsonParser`, `--root` filesystem jail, `tx_begin`/`tx_commit`/`tx_abort` isolation with single-file and multi-file (`target_paths`) groups, path-scoped `.apl` capability rules, `trit = 0` CanonFS quarantine, and signed `-1`/`0`/`+1` receipts (`ai_usability_eval.py` trials; TLC `14,227,489` states / `0` errors). |
| **Python SDK (`t81`)** | Stable (Bounded) | `v2.3.1` (`pyproject.toml`) | High | M3 `PyProviderGovernor` bindings + `t81.examples.stranger_proof` and the bundled CLI (`CPython 3.9–3.14` wheels); tested via `test_installed_sdk.py`. |
| **CLI** | Stable (Bounded) | `v2.3.1` | High | Grouped `--help` (`24` documented topics verified by `check_cli_docs_parity.py`), including `t81 receipt export`, `t81 receipt inspect` (offline ledger and bundle verification), and experimental `t81 enclave run`. |
| **JIT** | Experimental (Non-DCP) | `RFC-0028` / `RFC-0047` | Low | **Threaded Interpreter** only (not machine-code JIT); full equivalence not yet DCP Verified. |
| **TernaryOS / Cognitive Tiers** | Experimental (Non-DCP) | `RFC-00B0..00CE` / `spec/cognitive-tiers.md` | Mixed | Headless AArch64 QEMU enclave (`qemu-verification.yml`) and `T1–T5` cognitive tiers; explicitly excluded from DCP and general-purpose OS claims. |

**Maturity Levels:**
- **Stable:** Production-ready, API frozen, full test coverage.
- **Beta:** Functionally complete, potential API changes, good coverage.
- **Experimental:** Active research/prototyping, no stability guarantees.
- **Stub:** Skeleton code exists but no functional logic.

## 3. Cognitive Tier Status

| Tier | Name | Status | Notes |
| :--- | :--- | :--- | :--- |
| T1 | Symbolic | Experimental implementation | Non-DCP unless promoted through governance. |
| T2 | Reflective | Experimental implementation | Non-DCP unless promoted through governance. |
| T3 | Recursive | Experimental implementation | Non-DCP unless promoted through governance. |
| T4 | Distributed | Experimental implementation | Non-DCP unless promoted through governance. |
| T5 | Infinite | Experimental / partial | Non-DCP unless promoted through governance. |

## 4. Supported Toolchains

The following environments are explicitly supported and verified in CI:

| Platform | OS | Compiler | Status |
| :--- | :--- | :--- | :--- |
| **Linux (x86_64)** | Ubuntu 24.04 | GCC 14, Clang 18 | **Primary Tier** (Determinism Gate) |
| **Linux (ARM64)** | Ubuntu 24.04 | Clang 18 | **Primary Tier** (Determinism Gate) |
| **macOS (ARM64)** | macOS 14 | Clang (Apple) | Supported |
| **macOS (x86_64)** | macOS 13 | GCC 14 | Supported |
| **Windows (x86_64)** | Windows Server 2022 | MSVC (VS 2022) | Supported (Best Effort) |

## 5. Validation Ritual

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

Single-threaded safe mode:

```bash
cmake --build build --parallel 1
ctest --test-dir build --output-on-failure -j1
```

## 6. Source-of-Truth Links

- Architecture: `../architecture/OVERVIEW.md`
- Control center: `../status/PROJECT_CONTROL_CENTER.md`
- Implementation matrix: `../status/IMPLEMENTATION_MATRIX.md`
- Conformance analysis: `../explanation/ANALYSIS.md`
- Near-term tasks: `../status/TASKS.md`
- CI/gates: `ci.md`
