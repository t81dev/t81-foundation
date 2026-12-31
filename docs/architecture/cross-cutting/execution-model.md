# Cross-Cutting: Execution Model

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Cross-Cutting: Execution Model](#cross-cutting-execution-model)
  - [Purpose](#purpose)
  - [Execution Pathways](#execution-pathways)
  - [Current Maturity](#current-maturity)
  - [Key Invariants](#key-invariants)
  - [Indeterminate](#indeterminate)
  - [Evidence](#evidence)

<!-- T81-TOC:END -->


Status: Active  
Last Verified (UTC): 2026-12-29

> **Architecture File Style Guide**
> - Terminology mapping: "Interpreter" -> `runtime/vm/vm.cpp`; "Trace JIT" -> `runtime/vm/jit/jit_compiler.cpp`; "Trace object" -> `include/t81/jit/jit.hpp`.
> - Link style: repo-relative markdown links to concrete files only.
> - Diagram conventions: GitHub-renderable Mermaid only.
> - Maturity labels: `Frozen`, `Stable`, `Experimental`, `Stubbed`.

## Purpose

Define the runtime execution pathways and their current maturity/guarantee boundaries.

## Execution Pathways

```mermaid
flowchart TD
    P[Loaded Program] --> I[Interpreter step loop]
    I --> H[Hotspot counter]
    H --> T{threshold reached}
    T -- no --> I
    T -- yes --> J[JitCompiler trace recording]
    J --> C[Compile JitTrace]
    C --> X[Trace execute with policy hook]
    X --> D{deopt/policy deny}
    D -- deopt --> I
    D -- deny --> F[SecurityFault]
    D -- completed --> I
```
Diagram source: [`../diagrams/execution-model-flow.mmd`](../diagrams/execution-model-flow.mmd)

## Current Maturity

- Interpreter path: `Stable`, DCP-covered (including `canonical_fixed_authoritative()` scalar checks and `t81 vm run --canonfs-root --verify-determinism --json` repeat-digest verification, merged via #925 from `cursor/self-hosting-ternary-ai`).
- Trace/JIT path: `Experimental`, non-DCP until equivalence promotion (added via #925, `runtime/vm/jit/jit_compiler.cpp` guards comparison opcodes on `Int` register tags and deopts tagged float/fraction operands back to the interpreter).
- Non-canonical host-float transformer fast paths & `Tier5 -> Tier6` (`72,171` shape ceiling, merged via #925): bounded runtime inference paths (`SBDR1T2D` Dual-Rail + `t81.verify_subgraph` repair loop in `sdk/python/t81/tisc_codegen.py` + `examples/self-hosting-loop/bootstrap_loop.py`), kept explicitly distinct from DCP scalar guarantees.
- MCP subgraph path: `t81.run_subgraph` verifies and then executes a narrowed TISC subgraph in T81VM and returns a SHA3-512 receipt.
- Future native ternary execution profile: planned in spec/governance references, not current default runtime profile.

## Key Invariants

1. Interpreter and trace execution still pass through policy checks via hooks/callbacks.
2. Deopt transitions are explicit and deterministic in control flow.
3. Security denials terminate path via deterministic trap behavior.

## Indeterminate

- No claim here of full proof-level equivalence between interpreter and all JIT traces.
- This document does not establish performance guarantees.

## Evidence

- [`runtime/vm/vm.cpp`](../../../runtime/vm/vm.cpp)
- [`runtime/vm/internal/vm_ai_opcodes.inc`](../../../runtime/vm/internal/vm_ai_opcodes.inc)
- [`cli/cli/core/mcp_server.cpp`](../../../cli/cli/core/mcp_server.cpp)
- [`cli/cli/core/cmd_vm_tisc_ir.cpp`](../../../cli/cli/core/cmd_vm_tisc_ir.cpp)
- [`sdk/python/t81/tisc_codegen.py`](../../../sdk/python/t81/tisc_codegen.py)
- [`examples/self-hosting-loop/bootstrap_loop.py`](../../../examples/self-hosting-loop/bootstrap_loop.py)
- [`include/t81/jit/jit.hpp`](../../../include/t81/jit/jit.hpp)
- [`runtime/vm/jit/jit_compiler.cpp`](../../../runtime/vm/jit/jit_compiler.cpp)
- [`runtime/vm/jit/README.md`](../../../runtime/vm/jit/README.md)
- [`docs/process/product/DETERMINISTIC_CORE_PROFILE.md`](../../process/product/DETERMINISTIC_CORE_PROFILE.md)
- [`docs/governance/DETERMINISM_SURFACE_REGISTRY.md`](../../governance/DETERMINISM_SURFACE_REGISTRY.md)
