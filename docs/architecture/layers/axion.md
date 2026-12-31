# Axion Layer (Governance Engine)

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Axion Layer (Governance Engine)](#axion-layer-governance-engine)
  - [Purpose and Responsibilities](#purpose-and-responsibilities)
  - [Principal Data Structures and Interfaces](#principal-data-structures-and-interfaces)
  - [Internal Flow](#internal-flow)
  - [Key Invariants / Guarantees](#key-invariants--guarantees)
  - [Principal Failure Modes and Handling](#principal-failure-modes-and-handling)
  - [Indeterminate](#indeterminate)
  - [Evidence](#evidence)

<!-- T81-TOC:END -->


Status: Active  
Last Verified (UTC): 2026-12-29  
Maturity: `Stable` (bounded policy-governance surface)

> **Architecture File Style Guide**
> - Terminology mapping: "Axion Governance Engine" -> `runtime/kernel/axion/*.cpp`; "Policy model" -> `include/t81/axion/policy.hpp`; "Policy evaluation" -> `include/t81/axion/policy_engine.hpp`.
> - Link style: repo-relative markdown links to concrete files only.
> - Diagram conventions: GitHub-renderable Mermaid only.
> - Maturity labels: `Frozen`, `Stable`, `Experimental`, `Stubbed`.

## Purpose and Responsibilities

Provide deterministic governance decisions for VM syscall contexts and policy constraints (resource ceilings, loop/match/segment requirements, tensor hash allow-lists). `VerdictKind` has five values: `Allow`, `Deny`, `Defer`, `Warn`, and `Quarantine`.

The same `.apl` policy files also drive the agent control plane. The MCP server and `t81 hook eval` evaluate `allow-path`/`defer-path`/`deny-path` and `allow-cmd`/`defer-cmd`/`deny-cmd` rules and report a trit verdict (`+1` allow, `0` defer or quarantine, `-1` deny). MCP transaction verdicts are sealed as Ed25519 receipts.

## Principal Data Structures and Interfaces

- `Engine` interface (`evaluate(SyscallContext) -> Verdict`)  
  [`include/t81/axion/engine.hpp`](../../../include/t81/axion/engine.hpp)
- `Policy` structure and parser/bytecode fields  
  [`include/t81/axion/policy.hpp`](../../../include/t81/axion/policy.hpp)
- `PolicyEngine` implementation  
  [`include/t81/axion/policy_engine.hpp`](../../../include/t81/axion/policy_engine.hpp), [`runtime/kernel/axion/policy_engine.cpp`](../../../runtime/kernel/axion/policy_engine.cpp)
- Verdict kinds  
  [`include/t81/axion/verdict.hpp`](../../../include/t81/axion/verdict.hpp)
- VM integration callsites  
  [`runtime/vm/vm.cpp`](../../../runtime/vm/vm.cpp)
- MCP and hook path/command rule evaluation  
  [`cli/cli/core/mcp_internal/mcp_policy_eval.cpp`](../../../cli/cli/core/mcp_internal/mcp_policy_eval.cpp), [`cli/cli/core/mcp_server.cpp`](../../../cli/cli/core/mcp_server.cpp)
- Receipt sealing  
  [`runtime/src/crypto/ed25519_bundle.cpp`](../../../runtime/src/crypto/ed25519_bundle.cpp)

## Internal Flow

```mermaid
flowchart TD
    VM[VM syscall context] --> E[Engine::evaluate]
    E --> P{Policy loaded?}
    P -- no --> A[default allow path]
    P -- yes --> B[PolicyEngine::evaluate_internal]
    B --> C[limits: stack/instructions/recursion/reflection/meta]
    C --> D[requirements: loop/match/segment/axion/alignment]
    D --> R[Verdict Allow/Deny/Defer/Warn/Quarantine + reason]
    AG[MCP tool call or hook eval] --> PR[path and command rule evaluation]
    PR --> T[trit +1 / 0 / -1]
    T --> RC[Ed25519 receipt on MCP tx_commit]
```
Diagram source: [`../diagrams/axion-enforcement-flow.mmd`](../diagrams/axion-enforcement-flow.mmd)

## Key Invariants / Guarantees

1. Verdicts are deterministic for equal `SyscallContext` + policy.
2. Policy-deny conditions must produce canonical reason strings (consumed by VM trace/Axion logs).
3. Governance checks are integrated into VM instruction paths before protected effects.
4. Missing policy does not imply full sandbox guarantees; behavior remains bounded by configured engines and callsites. An interpreter created without an engine uses `make_allow_all_engine()`.
5. The MCP control plane protects `axion_root.apl` from agent mutation and requires a policy for `t81.tx_commit` and `t81.run_subgraph`.

## Principal Failure Modes and Handling

| Failure mode | Trigger surface | Handling |
| :--- | :--- | :--- |
| Policy parse failure | `parse_policy(...)` fails | VM may install deny-with-reason engine and trap guarded operations |
| Policy violation | limit/requirement not met | `VerdictKind::Deny` with canonical reason; VM returns `SecurityFault` |
| Unknown Axion bytecode op | policy bytecode decode path | deny with `"Unknown Axion opcode"` |
| Missing required trace evidence | loop/match/segment/alignment requirement unsatisfied | deterministic deny |
| Policy root mutation | agent transaction targets `axion_root.apl` | `ERR_IMMUTABLE_POLICY_ROOT` |
| Deferred agent change | `defer-path` rule matches | `trit=0` quarantine in CanonFS pending `t81 receipt approve` or `reject` |
| Hook deferral or denial | `t81 hook eval` matches a defer or deny rule | exit code `2` with `t81.hook-eval.v1` |

## Indeterminate

- This document does not assert formal proof of total policy completeness for all future opcode additions.
- It does not assert governance semantics for experimental tiers beyond current callsites.

## Evidence

- [`include/t81/axion/engine.hpp`](../../../include/t81/axion/engine.hpp)
- [`include/t81/axion/policy.hpp`](../../../include/t81/axion/policy.hpp)
- [`include/t81/axion/policy_engine.hpp`](../../../include/t81/axion/policy_engine.hpp)
- [`runtime/kernel/axion/policy_engine.cpp`](../../../runtime/kernel/axion/policy_engine.cpp)
- [`runtime/kernel/axion/engine.cpp`](../../../runtime/kernel/axion/engine.cpp)
- [`runtime/vm/vm.cpp`](../../../runtime/vm/vm.cpp)
- [`spec/axion-kernel.md`](../../../spec/axion-kernel.md)
- [`include/t81/axion/verdict.hpp`](../../../include/t81/axion/verdict.hpp)
- [`cli/cli/core/mcp_internal/mcp_policy_eval.cpp`](../../../cli/cli/core/mcp_internal/mcp_policy_eval.cpp)
- [`cli/cli/core/mcp_server.cpp`](../../../cli/cli/core/mcp_server.cpp)
- [`runtime/src/crypto/ed25519_bundle.cpp`](../../../runtime/src/crypto/ed25519_bundle.cpp)
