# T81 Foundation: Architecture Overview

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 Foundation: Architecture Overview](#t81-foundation-architecture-overview)
  - [1. Guiding Principles](#1-guiding-principles)
  - [2. Build Graph (Authoritative Targets)](#2-build-graph-authoritative-targets)
  - [3. Concurrent Workstream View](#3-concurrent-workstream-view)
  - [4. End-to-End Flow](#4-end-to-end-flow)
  - [5. Determinism and Verification Plane](#5-determinism-and-verification-plane)
  - [6. Runtime Contract Boundary](#6-runtime-contract-boundary)
  - [7. Key Architectural Boundaries](#7-key-architectural-boundaries)
  - [8. Numeric API Consolidation and Compatibility](#8-numeric-api-consolidation-and-compatibility)
  - [9. Architecture Drift Controls](#9-architecture-drift-controls)
  - [10. Near-Term Architecture Work (Open)](#10-near-term-architecture-work-open)
  - [11. Glossary (Project Terms)](#11-glossary-project-terms)
  - [12. Local Verification Ritual (Single-Threaded Safe Mode)](#12-local-verification-ritual-single-threaded-safe-mode)
  - [13. Ownership Map](#13-ownership-map)

<!-- T81-TOC:END -->


This document maps the current T81 codebase architecture: build graph, runtime flow, verification surfaces, and cross-repo runtime boundary contracts.

**Status scope:** the `v4.1.0` substrate as of December 30, 2026. The layer-by-layer reference is [`../architecture/OVERVIEW.md`](../architecture/OVERVIEW.md).

______________________________________________________________________

## 1. Guiding Principles

- **Spec semantics are authoritative:** `../../spec` defines normative behavior. If implementation diverges, resolve in favor of spec semantics.
- **Determinism first:** deterministic core paths must preserve reproducible outputs and auditable traces, adhering to the Strict Determinism Profile (`../../spec/determinism-profile.md`). Determinism claims are bounded by [`DETERMINISM_SURFACE_REGISTRY.md`](../governance/DETERMINISM_SURFACE_REGISTRY.md).
- **Policy before side effects:** Axion evaluates policy before privileged or sensitive effects.
- **Layered composition via CMake:** components are separated by responsibility and linked through explicit target dependencies.
- **Optimization without semantic drift:** optimizations on deterministic core paths must preserve canonical behavior. The trace-JIT path is experimental and non-DCP.

Applied examples:
- Determinism: cross-arch CI gates compare T81Lang and T3_K artifact hashes for stable replay guarantees.
- Layering: `t81_tool_cli` depends on the frontend, TISC, VM, provider, and crypto libraries for runtime behavior.
- Spec authority: behavior changes route through `../../spec/` and RFC flow before becoming implementation contracts.

______________________________________________________________________

## 2. Build Graph (Authoritative Targets)

The authoritative build graph starts at `../../CMakeLists.txt` and declares most libraries under `../../runtime/src/`. It includes static libraries, interface libraries, executables, tests, optional Python bindings, and optional benchmarks.

| Target | Kind | Responsibilities | Depends On |
| --- | --- | --- | --- |
| `t81_core` | STATIC | Core numerics, TISC encoding, CanonFS and RFC-00D1 interchange, codecs, hashing, soft math | (none) |
| `t81_crypto` | STATIC | Ed25519 receipt sealing and verification | (none) |
| `t81_isa` | STATIC | TISC binary emitter, pretty printer, binary I/O | `t81_core` |
| `t81_axion` | STATIC | Axion policy engine | `t81_core` |
| `t81_experimental` | STATIC | Cognitive tier, distributed, and Hanoi lineage code | `t81_core` |
| `t81_io` | STATIC | Tensor/model I/O helpers | `t81_core` |
| `t81_ffi` | STATIC | FFI dispatcher | `t81_core` |
| `t81_c_api` | STATIC | C ABI surface for selected runtime/core functions | `t81_core` |
| `t81_vm` | STATIC | T81VM interpreter, memory, tensor helpers, policy trace bridge, experimental trace-JIT | `t81_core`, `t81_isa`, `t81_axion`, `t81_ffi`, `t81_experimental` |
| `t81_dpe` | STATIC (optional) | DPE task graph and epoch commit (`T81_ENABLE_DPE`) | `t81_core`, `t81_vm` |
| `t81_provider` | STATIC | Provider governance and DPE/MCP coordination | `t81_core`, `t81_axion`, `t81_crypto` |
| `t81_provider_adapters` | STATIC | VM and controlled provider adapters | `t81_provider`, `t81_vm`, `t81_isa` |
| `t81_lang_frontend` | STATIC | Lexer, parser, semantic analyzer, IR generator (T81Lang frontend) | `t81_core` |
| `t81_llvm` | INTERFACE (STATIC when LLVM is enabled) | LLVM-facing adapter layer | `t81_core` |
| `t81_tool_model` | STATIC | Weights and model tooling | `t81_core` |
| `t81_tool_cli` | STATIC | CLI driver, 17-tool MCP server, receipt commands | `t81_lang_frontend`, `t81_isa`, `t81_vm`, `t81_tool_model`, `t81_provider`, `t81_crypto` |
| `t81_decode` | STATIC | Decoder | `t81_tool_cli`, `t81_vm`, `t81_tool_model` |
| `t81` | EXECUTABLE | Main CLI entry point | `t81_decode`, `t81_lang_frontend`, `t81_isa`, `t81_vm`, `t81_tool_cli`, `t81_axion` |
| `_t81` | MODULE (optional) | `pybind11` Python bindings (`T81_BUILD_PYTHON_BINDINGS`) | `t81_core`, `t81_axion`, `t81_lang_frontend`, `t81_isa`, `t81_vm`, `t81_provider`, `t81_provider_adapters`, `t81_crypto` |
| `benchmark_runner` (subdir) | EXECUTABLE (optional) | Benchmark suite | `t81_lang_frontend`, `t81_tool_model`, `t81_dpe` or `t81_vm`, Google Benchmark |

Notes:
- CMake defaults to `cxx_std_23`; a compatibility lane remains available via `-DT81_USE_CXX23=OFF`.
- CMake is the only supported authoritative build surface in this repository.
- Build switches include `T81_BUILD_TESTS`, `T81_BUILD_EXAMPLES`, `T81_BUILD_BENCHMARKS`, `T81_BUILD_FUZZ_TESTS`, `T81_BUILD_TUI`, and `T81_ENABLE_DPE`. See `../../cmake/Options.cmake`.
- Optional external dependencies: `pybind11` (Python module) and Google Benchmark (`research/benchmarks/` target).

______________________________________________________________________

## 3. Concurrent Workstream View

The repository is developed as multiple active streams that share deterministic contracts and CI gates.

```mermaid
graph LR
    subgraph A["Language + VM Stream"]
        A1["T81Lang Frontend"]
        A2["TISC Tooling"]
        A3["T81VM + experimental Trace-JIT"]
        A1 --> A2 --> A3
    end

    subgraph B["Numerics + Runtime Substrate"]
        B1["T81Int / T81Float / T81BigInt"]
        B2["Tensor + CanonFS"]
        B3["Axion Safety Engine"]
        B4["Cognitive Tiers (Cog)"]
        B1 --> B2 --> B3 --> B4
    end

    subgraph C["Model + Quantization Stream"]
        C1["weights import/info"]
        C2["T3_K Quantization + Policy Gates"]
        C3["GGUF / t81w Artifacts"]
        C1 --> C2 --> C3
    end

    subgraph E["Control Plane + Receipts"]
        E1["MCP server + t81 hook eval"]
        E2["Axion policy evaluation"]
        E3["Ed25519 receipts"]
        E1 --> E2 --> E3
    end

    subgraph D["Verification + Governance"]
        D1["CTest + Fuzz/Property"]
        D2["Repro Gates (T3_K, T81Lang)"]
        D3["Runtime Contract Sync"]
        D4["Spec + RFC Governance"]
        D1 --> D2 --> D3 --> D4
    end

    A3 --> D1
    B3 --> D1
    C3 --> D2
    E3 --> D1
    D4 --> A1
    D4 --> B1
    D4 --> C1
```

How to read this:
- `Language + VM` produces and executes deterministic bytecode.
- `Numerics + Runtime` defines canonical arithmetic/tensor behavior and policy enforcement.
- `Model + Quantization` produces reproducible model artifacts (`t81w` and GGUF/T3_K).
- `Control Plane + Receipts` gates agent actions through Axion and records signed receipts.
- `Verification + Governance` continuously validates all streams and feeds requirements back into implementation.

______________________________________________________________________

## 4. End-to-End Flow

```mermaid
graph TD
    subgraph Language Toolchain
        A["T81Lang Source (.t81)"] --> B["Lexer"]
        B --> C["Parser"]
        C --> D["AST"]
        D --> E["SemanticAnalyzer"]
        E --> F["IRGenerator"]
        F --> G["TISC IR"]
        G --> H["BinaryEmitter / BinaryIO"]
        H --> I["TISC Program / Bytecode"]
    end

    subgraph Runtime
        I --> J["T81VM Interpreter"]
        J --> K["Trace Hotspot Detection"]
        K --> L["Trace JIT Compile (experimental)"]
        L --> M["Compiled Trace Execute"]
    end

    subgraph Safety and Audit
        J --> N["Axion Policy Checks"]
        M --> N
        N --> O["Axion Events / Reasons / Verdicts"]
    end

    subgraph Model and Tensor Tooling
        P["safetensors / gguf / t81w"] --> Q["weights tooling"]
        Q --> R["tensor pools / handles"]
        R --> J
    end

    subgraph Agent Control Plane
        S["MCP client / hook"] --> T["t81 mcp serve / t81 hook eval"]
        T --> N
        T --> U["Ed25519 receipt"]
    end
```

Primary stages:
1. Frontend compiles `.t81` source to validated TISC IR.
2. TISC layer serializes IR to deterministic bytecode.
3. T81VM executes via the reference interpreter. The trace-JIT path is experimental.
4. Axion enforces policy and records boundary/fault events for replay and audit.
5. Weights/tensor tooling feeds model tensors into runtime via canonical handles.
6. Agent requests enter through the MCP server or `t81 hook eval`, are evaluated by Axion, and can produce signed receipts.

Failure boundaries:
- Lexer/parser/semantic failures stop before IR emission and surface diagnostics via CLI.
- VM/Axion faults are deterministic traps with auditable reason codes and trace events.

______________________________________________________________________

## 5. Determinism and Verification Plane

Architecture is enforced by automated gates, not just design intent:

- **Build + full test ritual:** CMake + CTest matrix in `../../CMakeLists.txt`.
- **Extended fuzz/property/Axion checks:** optional but standard pre-release validation.
- **Cross-arch reproducibility gates:** T3_K and T81Lang hash gates in CI.
- **Repro ledger workflow:** scheduled artifact generation for reproducibility evidence.
- **Runtime contract sync checks:** script-backed verification against runtime boundary pins.

Operational sources:
- `../reference/ci.md`
- `../../.github/workflows/ci.yml`
- `../../.github/workflows/repro-ledger.yml`
- `../../scripts/ci/t3k_repro_gate.py`
- `../../scripts/ci/t81lang_repro_gate.py`
- `../../scripts/ci/check_architecture_targets.py`
- `../../scripts/ci/check_legacy_core_numeric_includes.py`
- `../../scripts/ci/check_legacy_core_numeric_type_usage.py`
- `../../scripts/ci/check_legacy_v1_numeric_includes.py`
- `../../scripts/ci/check_core_numeric_wrapper_thinness.py`
- `../../scripts/check-runtime-contract-sync.py`

| Gate / Tool | Purpose | Source |
| --- | --- | --- |
| Build + test ritual | Compile and run deterministic baseline suite | `../../CMakeLists.txt`, CTest |
| T3_K reproducibility gate | Validate cross-run/cross-arch reproducibility of T3_K artifacts | `../../scripts/ci/t3k_repro_gate.py` |
| T81Lang reproducibility gate | Validate deterministic compile/hash behavior | `../../scripts/ci/t81lang_repro_gate.py` |
| Architecture target sync gate | Check `ARCHITECTURE.md` target table against `../../CMakeLists.txt` | `../../scripts/ci/check_architecture_targets.py` |
| Legacy numeric include policy gate | Block new includes of compatibility-only `t81/core/{bigint,fraction}.hpp` | `../../scripts/ci/check_legacy_core_numeric_includes.py` |
| Legacy numeric type-usage policy gate | Block new source-level use of compatibility-only `t81::core::{BigInt,Fraction}` | `../../scripts/ci/check_legacy_core_numeric_type_usage.py` |
| Legacy v1 implementation include policy gate | Block new includes of migration-only `t81/core/{T81BigInt,T81Fraction}.hpp` | `../../scripts/ci/check_legacy_v1_numeric_includes.py` |
| Core wrapper thinness policy gate | Keep `../../runtime/isa/types/{bigint,fraction}.cpp` adapter-only and block arithmetic implementation tokens | `../../scripts/ci/check_core_numeric_wrapper_thinness.py` |
| Runtime contract sync gate | Verify runtime boundary pin and policy coherence | `../../scripts/check-runtime-contract-sync.py` |

______________________________________________________________________

## 6. Runtime Contract Boundary

T81 uses an explicit cross-repo runtime semantics boundary:

- **`t81-foundation` owns:** normative semantics, language/ISA intent, architectural invariants.
- **`t81-vm` owns:** executable runtime compatibility artifacts and VM host ABI contract for that separate repository. This repository also builds its own T81VM interpreter in `../../runtime/vm/`.
- **pinned contract marker:** `../../spec/contracts/runtime-contract.json`.
- **Boundary policy document:** [`runtime-semantics-boundary.md`](runtime-semantics-boundary.md).

This split keeps semantic governance stable while allowing runtime implementation to evolve under explicit compatibility contracts.

______________________________________________________________________

## 7. Key Architectural Boundaries

- **Frontend vs Runtime:** `t81_lang_frontend` produces typed/validated IR; it does not execute programs.
- **TISC Format vs VM Execution:** `t81_isa` defines program representation; `t81_vm` executes it via the interpreter.
- **Core as substrate:** `t81_core` provides shared primitives/services (CanonFS, codecs, hashing, numerics) and is the dependency root.
- **Policy vs performance:** Axion policy checks and trace logging remain mandatory on interpreter paths.
- **Control plane vs runtime:** the MCP server in `t81_tool_cli` mediates agent requests and relies on Axion, CanonFS, and the crypto library.
- **Substrate vs ecosystem:** IDE plugins, CI actions, and orchestrators live outside this repository ([`SUBSTRATE_ECOSYSTEM_BOUNDARY.md`](../architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md)).
- **Model tooling vs execution:** `weights` tooling transforms/loads tensors; T81VM consumes handles without changing provenance semantics.

______________________________________________________________________

## 8. Numeric API Consolidation and Compatibility

The repository now treats canonical numeric types as the primary API and keeps
legacy core numerics as compatibility shims:

- Canonical path for new code:
  - `t81/bigint.hpp` (`t81::T81BigInt`)
  - `t81/fraction.hpp` (`t81::T81Fraction`)
  - `t81::v1` numerics for performance-oriented code paths
- Compatibility path (legacy callers):
  - `t81::core::BigInt` now delegates to canonical `t81::T81BigInt`
  - `t81::core::Fraction` formatting canonicalizes through `t81::T81Fraction`

Migration policy:
- Do not add new feature work to `t81::core::{BigInt,Fraction}`.
- Keep compatibility behavior stable until explicit removal RFC.
- Route new arithmetic/perf work through canonical headers and `t81::v1`.
- Treat `t81/core/{T81BigInt,T81Fraction}.hpp` as migration-only implementation
  headers and block new direct includes via CI policy gates.

______________________________________________________________________

## 9. Architecture Drift Controls

- **Target-table sync gate:** `scripts/ci/check_architecture_targets.py` verifies that this document's build-target table matches `CMakeLists.txt`.
- **Runtime boundary sync gate:** `scripts/check-runtime-contract-sync.py` verifies runtime contract pinning and policy documents are coherent.
- **Cross-arch reproducibility gates:** CI compares deterministic artifacts across architecture lanes for T81Lang and T3_K workflows.

These controls are required to keep architecture documentation operationally accurate rather than aspirational.

______________________________________________________________________

## 10. Near-Term Architecture Work (Open)

Current work is tracked in [`../BUILDABLE_NEXT_STEPS.md`](../BUILDABLE_NEXT_STEPS.md) and [`../ROADMAP.md`](../ROADMAP.md). The priority lanes are:

- **RFC-00D1 CanonFS interchange hardening** within the accepted v1 contract.
- **Deterministic runtime and CLI stability**, including the MCP control plane and receipts.
- **CI portability** across Linux, macOS, Windows, and ARM64.
- **Newcomer and handoff clarity.**

Active research holds are listed in [`../reference/STATUS.md`](../reference/STATUS.md).

______________________________________________________________________

## 11. Glossary (Project Terms)

- **Axion:** safety/policy enforcement engine that emits deterministic verdicts and trace metadata.
- **CanonFS:** deterministic storage and retrieval substrate used by runtime/model tooling.
- **T81VM:** deterministic virtual machine that executes TISC bytecode with 81 registers and Base-81 alignment. HanoiVM is the historical lineage retained in `research/experimental/hanoi/`.
- **TISC:** Ternary instruction representation and binary format executed by T81VM. The current version is v1.9.0 with 209 opcodes. It supports 81 registers (R0-R80) including the Axion System Window.
- **MCP control plane:** the 17-tool native JSON-RPC server exposed by `t81 mcp serve` under RFC-00D8.
- **Receipt:** an Ed25519-sealed record of a governed decision under RFC-00D4 and RFC-00D6.
- **T3_K:** ternary quantization format/policy path used in model artifact workflows.
- **Cognitive Tiers:** Experimental higher-order logic constructs (Symbolic, Reflective, Recursive, Distributed, Infinite) integrated into the VM.

______________________________________________________________________

## 12. Local Verification Ritual (Single-Threaded Safe Mode)

When host stability is constrained, run the required ritual in single-threaded mode:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel 1
ctest --test-dir build --output-on-failure -j1
```

Optional extended suite (single-threaded):

```bash
ctest --test-dir build -R "fuzz|property|axion" --schedule-random -j1
```

______________________________________________________________________

## 13. Ownership Map

| Component | Directory | Primary Maintainers | Spec Authority |
| :--- | :--- | :--- | :--- |
| **T81Lang** | `../../runtime/lang/frontend/`, `../../include/t81/frontend/` | @t81dev | `../../spec/t81lang-spec.md` |
| **TISC** | `../../runtime/isa/`, `../../include/t81/isa/` | @t81dev | `../../spec/tisc-spec.md`, `../../spec/tisc/` |
| **T81VM** | `../../runtime/vm/`, `../../include/t81/vm/` | @t81dev | `../../spec/t81vm-spec.md` |
| **Axion** | `../../runtime/kernel/axion/`, `../../include/t81/axion/` | @t81dev | `../../spec/axion-kernel.md` |
| **CanonFS** | `../../runtime/fs/`, `../../include/t81/canonfs/` | @t81dev | `../../spec/rfcs/RFC-0054-canonfs-object-identity-and-persistence-contract.md`, `../../spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md` |
| **MCP control plane** | `../../cli/cli/core/mcp_server.cpp`, `../../cli/cli/core/mcp_internal/` | @t81dev | `../../spec/rfcs/RFC-00D8-mcp-compact-envelope.md` |
| **Receipts** | `../../runtime/src/crypto/`, `../../cli/cli/core/cmd_receipt.cpp` | @t81dev | `../../spec/rfcs/RFC-00D4-accountable-decision-bundle.md`, `../../spec/rfcs/RFC-00D9-receipt-backed-capability-elevation.md` |
| **Python SDK** | `../../sdk/python/t81/` | @t81dev | `../../docs/governance/SUBSTRATE_CONTRACTS.json` |
| **Cognitive** | `../../research/experimental/tiers/cog/`, `../../include/t81/cog/` | @t81dev | `../../spec/cognitive-tiers.md` |
| **Numerics** | `../../runtime/isa/types/`, `../../include/t81/types/` | @t81dev | `../../spec/t81-data-types.md` |
| **CI/Scripts** | `../../.github/`, `../../scripts/` | @t81dev | `../reference/ci.md` |
