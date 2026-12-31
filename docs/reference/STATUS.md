# T81 Foundation – Current Status

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 Foundation – Current Status](#t81-foundation-–-current-status)
  - [1. Snapshot](#1-snapshot)
    - [Active holds (unchanged)](#active-holds-unchanged)
  - [2. Component Maturity](#2-component-maturity)
  - [3. Cognitive Tier Status](#3-cognitive-tier-status)
  - [4. Supported Toolchains](#4-supported-toolchains)
  - [5. Validation Ritual](#5-validation-ritual)
  - [6. Source-of-Truth Links](#6-source-of-truth-links)

<!-- T81-TOC:END -->


> **Source of Truth:** This document defines the **current operational state** of the project (what is true today). Prefer this page together with [`../architecture/OVERVIEW.md`](../architecture/OVERVIEW.md) and [`../releases/v4.1.0.md`](../releases/v4.1.0.md). For future plans, see [`../ROADMAP.md`](../ROADMAP.md) / [`../BUILDABLE_NEXT_STEPS.md`](../BUILDABLE_NEXT_STEPS.md). For version history, see [CHANGELOG.md](CHANGELOG.md).

**Last Updated:** 2026-12-30  
**Status:** Active research instrument on locked substrate **`v4.1.0`** (governance-controlled core with mixed maturity). Not production-ready. Software ternary on binary hosts does not establish native ternary hardware superiority.

## 1. Snapshot

- **Release surface:** Locks / SDK at **`4.1.0`** — `PUBLIC_API_LOCK.json`, `SUBSTRATE_CONTRACTS.json`, `pyproject.toml` (`t81==4.1.0`), frozen **TISC v1.9.0** (209 opcodes; core `0–173` frozen). See [`SUBSTRATE_ECOSYSTEM_BOUNDARY.md`](../architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md).
- **Clearest shippable value:** OS-independent **Axion** `{-1,0,+1}` agent airlock — **17-tool** native C++ MCP (`t81 mcp init`/`serve`, RFC-00D8), `t81 hook eval`, DPE `tx_begin`/`tx_commit`/`tx_abort` (TLA+ `DpeBatchCommit`), CanonFS + RFC-00D1 interchange, native Ed25519 receipts (`RFC-00D4`/`00D6`, including `t81 receipt verify-packet`).
- **Runtime:** Deterministic VM interpreter (DCP-bounded), Dual-Rail / SBDR1T2D research kernels (governed non-DCP), T81Lang frontend, fail-closed Axion before side effects.
- **Observation (2026-12-30):** `origin/main` is `56ec261d6` (`#997`), which adds the governed TernaryOS CLI after `#995` and `#996`. Public headers under `include/t81/**` remain frozen; `T81BigInt::str()` sign-magnitude rendering is a recorded discrepancy, not a header change. CI-04 stays open: the 2026-12-30 nightly failed after the macOS arm64 runner was not acquired.
- Determinism claims remain strictly registry-bounded ([`DETERMINISM_SURFACE_REGISTRY.md`](../governance/DETERMINISM_SURFACE_REGISTRY.md)).

### Active holds (unchanged)

| Hold | Disposition |
| :--- | :--- |
| `F01` M1–M6 | `STOP` |
| `H01` / Inv 10A | Physical evaluation `BLOCKED` |
| `SCG-08` Option A | `CLOSED` (H02-A supported; software limbs falsified; `RFC-00E1`) |
| `SCG-08` Option B | `UNAUTHORIZED` |
| `T81-AIOPT-001` M2 | `EXECUTION_BLOCKED` |
| Horizon D / `DEC-004` neural OS | `PLANNED ONLY` |
| `RFC-00D0` TCP/IP | Design-led — not an implementation priority |
| `H07` | `PARTIALLY SUPPORTED` (regime-bounded); Protocol 001 not ready |

Authorization (Axion) ≠ cryptographic authenticity (Ed25519) ≠ provenance truth (CanonFS hashes).

## 2. Component Maturity

| Component | Maturity | Spec / Contract | Notes |
| :--- | :--- | :--- | :--- |
| **Core Data Types** | Frozen (DCP Verified) | `spec/t81-data-types.md` | `PUBLIC_API_LOCK.json` **v4.1.0**; soft-float / RFC-0030 |
| **TISC ISA** | Frozen (DCP Verified) | `v1.9.0-Stable` / `RFC-00D6` | 209 opcodes; core `0–173` frozen |
| **T81VM** | Stable (Interpreter DCP Verified) | `spec/t81vm-spec.md` | Dual-Rail / accelerators governed non-DCP |
| **T81Lang** | Stable (Governed non-DCP) | `spec/t81lang-spec.md` | Prefer `t81 code …` as primary workflow |
| **Axion Governance** | Stable (Bounded) | `spec/axion-kernel.md` | Fail-closed; immutable `axion_root.apl` |
| **CanonFS** | Stable (Bounded) | `RFC-0054` / **RFC-00D1 accepted** | Integrity ≠ provenance truth; no symlink/archive in v1 |
| **Native C++ MCP** | Stable (Bounded) | **RFC-00D8** (17 tools) | PathJail; `policy_preflight` / `receipt_inspect` / Dual-Rail tools |
| **Python SDK (`t81`)** | Stable (Bounded) | **`t81==4.1.0`** | `McpClient`, `AdvisoryProposer`, CPython 3.9–3.14 |
| **CLI** | Stable (Bounded) | v4.1.0 | Docs parity via `check_cli_docs_parity.py`; experimental enclave/TUI/frontends opt-in or non-beginner |
| **JIT** | Experimental (Non-DCP) | `RFC-0028` / `RFC-0047` | Threaded interpreter — not machine-code JIT DCP |
| **TernaryOS / tiers** | Experimental (Non-DCP) | `spec/cognitive-tiers.md` | Headless enclave; not a general-purpose OS |

**Maturity labels:** Frozen / Stable / Bounded / Experimental / Stub / Planned — never equate Stable with production certification.

## 3. Cognitive Tier Status

| Tier | Name | Status | Notes |
| :--- | :--- | :--- | :--- |
| T1 | Symbolic | Experimental | Non-DCP unless promoted |
| T2 | Reflective | Experimental | Non-DCP unless promoted |
| T3 | Recursive | Experimental | Non-DCP unless promoted |
| T4 | Distributed | Experimental | Non-DCP unless promoted |
| T5 | Infinite | Experimental / partial | Non-DCP unless promoted |

## 4. Supported Toolchains

| Platform | OS | Compiler | Status |
| :--- | :--- | :--- | :--- |
| **Linux (x86_64)** | Ubuntu 24.04 | GCC 14, Clang 18 | **Primary** (determinism gate) |
| **Linux (ARM64)** | Ubuntu 24.04 | Clang 18 | **Primary** (determinism gate) |
| **macOS (ARM64)** | macOS 14+ | Apple Clang | Supported |
| **macOS (x86_64)** | macOS 13+ | GCC / Clang | Supported |
| **Windows (x86_64)** | Windows Server 2022 | MSVC / clang-cl | Supported (best effort) |

Default builds leave experimental C/Rust/Python→MLIR/LLVM frontends, `llama-run`, and `onnx-run` **OFF** unless configured with the matching `-DT81_ENABLE_*=ON` flags. Prefer airlock / CanonFS / CI lanes over expanding those frontends.

## 5. Validation Ritual

On 8 GB hosts prefer targeted builds:

```bash
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --target t81 -j4
ctest --test-dir build -R '<regex>' --output-on-failure
```

Full inventory (heavier):

```bash
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

## 6. Source-of-Truth Links

- Architecture: [`../architecture/OVERVIEW.md`](../architecture/OVERVIEW.md)
- Substrate boundary: [`../architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md`](../architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md)
- Release notes: [`../releases/v4.1.0.md`](../releases/v4.1.0.md)
- Determinism registry: [`../governance/DETERMINISM_SURFACE_REGISTRY.md`](../governance/DETERMINISM_SURFACE_REGISTRY.md)
- Agent sidecar quickstart: [`../user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md`](../user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md)
- Buildable next steps: [`../BUILDABLE_NEXT_STEPS.md`](../BUILDABLE_NEXT_STEPS.md)
- Hypothesis register: [`../research/continuity/HYPOTHESIS_REGISTER_v1.json`](../research/continuity/HYPOTHESIS_REGISTER_v1.json)
