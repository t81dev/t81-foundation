# Cross-Cutting: Governance and Axion Enforcement

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Cross-Cutting: Governance and Axion Enforcement](#cross-cutting-governance-and-axion-enforcement)
  - [Purpose](#purpose)
  - [Enforcement Path](#enforcement-path)
  - [Enforcement Points](#enforcement-points)
  - [Auditability Mechanisms](#auditability-mechanisms)
  - [Indeterminate](#indeterminate)
  - [Evidence](#evidence)

<!-- T81-TOC:END -->


Status: Active  
Last Verified (UTC): 2026-12-29

> **Architecture File Style Guide**
> - Terminology mapping: "Governance policy" -> `docs/governance/*`; "Axion policy engine" -> `runtime/kernel/axion/policy_engine.cpp`; "VM enforcement points" -> `runtime/vm/vm.cpp`.
> - Link style: repo-relative markdown links to concrete files only.
> - Diagram conventions: GitHub-renderable Mermaid only.
> - Maturity labels: `Frozen`, `Stable`, `Experimental`, `Stubbed`.

## Purpose

Describe how governance policy is translated into runtime enforcement and auditable verdict traces.

## Enforcement Path

```mermaid
sequenceDiagram
    participant GOV as Governance Docs/Policy
    participant MCP as Native C++ MCP (RFC-00D8)
    participant VM as VM Dispatch
    participant AX as Axion Engine
    participant LOG as Axion Event Log

    GOV->>AX: immutable axion_root.apl + require-prog-sha3-512 policy
    MCP->>AX: tx_commit / verify_subgraph admission gate
    VM->>AX: evaluate syscall / kStep context
    AX-->>VM: Verdict (Allow/Deny/Defer/Warn/Quarantine + reason)
    VM->>LOG: record canonical event reason
    VM-->>MCP: continue, SecurityFault, or tx_abort (-1)
```
Diagram source: [`../diagrams/governance-enforcement-sequence.mmd`](../diagrams/governance-enforcement-sequence.mmd)

## Enforcement Points

- Pre-dispatch instruction checks (`kStep`)
- Privileged/meta operation checks (`AxRead/AxSet/AxVerify`, meta events)
- JIT trace enter/exit/deopt checks (`Int`-tag comparison deopt guards added via #925)
- CanonFS hook integration for read/write/publish/revoke paths (and conditional CanonFS auto-attach in `cli/cli/core/driver.cpp` so `.t81_canonfs` is opened only when `T81_CANONFS_ROOT` is set or `TLoadHash`/`WLOAD`/`WeightsLoad`/`AxRead`/`AxSet` appears)
- Native C++ MCP pre-commit airlock (`cli/cli/core/mcp_server.cpp`): immutable `axion_root.apl` protection (`ERR_IMMUTABLE_POLICY_ROOT`), KEV/advisory fail-closed gating, plus `cursor/self-hosting-ternary-ai` (merged via #925) `require-prog-sha3-512:` program pinning, `sbdr_path` `SBDR1T2D` `K* = 0` weight mounting, `.tisc` `Program` archive validation (`ERR_POLICY_HASH_DENIED`; the separate `cli/auto_quantize_gate.py` gate reports `ERR_QUALITY_GATE_FAILED`), and offline Ed25519 receipt bundles via `t81 receipt export`
- `t81 hook eval` PreToolUse bridge for path and command gating, and `RFC-00D9` capability elevation through `t81 receipt`

## Auditability Mechanisms

- Canonical `Verdict.reason` strings in VM/Axion event logs
- Native C++23 Ed25519 `RFC-00D4`/`00D6` receipt sealing (`runtime/src/crypto/ed25519_bundle.cpp`) and `#914` imported `source_sha3_512` receipt handoff binding
- Governance CI checks for overclaim, freeze integrity, structure, and policy hygiene
- Repro ledger artifacts that capture trace/test outputs

## Indeterminate

- This document does not claim full formal verification of all policy decision trees.
- It does not claim complete semantic coverage for every future privileged opcode addition.

## Evidence

- [`runtime/kernel/axion/policy_engine.cpp`](../../../runtime/kernel/axion/policy_engine.cpp)
- [`runtime/kernel/axion/engine.cpp`](../../../runtime/kernel/axion/engine.cpp)
- [`runtime/vm/vm.cpp`](../../../runtime/vm/vm.cpp)
- [`runtime/kernel/axion/canonfs_hook.cpp`](../../../runtime/kernel/axion/canonfs_hook.cpp)
- [`cli/cli/core/mcp_server.cpp`](../../../cli/cli/core/mcp_server.cpp)
- [`cli/cli/core/mcp_internal/mcp_policy_eval.cpp`](../../../cli/cli/core/mcp_internal/mcp_policy_eval.cpp)
- [`cli/cli/core/cmd_receipt_elevation.cpp`](../../../cli/cli/core/cmd_receipt_elevation.cpp)
- [`cli/cli/core/driver.cpp`](../../../cli/cli/core/driver.cpp)
- [`runtime/src/crypto/ed25519_bundle.cpp`](../../../runtime/src/crypto/ed25519_bundle.cpp)
- [`docs/governance/`](../../governance)
- [`.github/workflows/ci.yml`](../../../.github/workflows/ci.yml)
- [`.github/workflows/repro-ledger.yml`](../../../.github/workflows/repro-ledger.yml)
