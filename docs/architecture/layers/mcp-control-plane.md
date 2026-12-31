# MCP Control Plane Layer

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [MCP Control Plane Layer](#mcp-control-plane-layer)
  - [Purpose and Responsibilities](#purpose-and-responsibilities)
  - [Principal Data Structures and Interfaces](#principal-data-structures-and-interfaces)
  - [Tool Surface](#tool-surface)
  - [Transaction Flow](#transaction-flow)
  - [Key Invariants / Guarantees](#key-invariants--guarantees)
  - [Principal Failure Modes and Handling](#principal-failure-modes-and-handling)
  - [Indeterminate](#indeterminate)
  - [Evidence](#evidence)
  - [Acceptance Criteria](#acceptance-criteria)

<!-- T81-TOC:END -->


Status: Active  
Last Verified (UTC): 2026-12-30  
Maturity: `Stable` (bounded, governed non-DCP)

> **Architecture File Style Guide**
> - Terminology mapping: "MCP server" -> `cli/cli/core/mcp_server.cpp`; "MCP internals" -> `cli/cli/core/mcp_internal/`; "Receipts" -> `cli/cli/core/cmd_receipt.cpp` + `cli/cli/core/cmd_receipt_elevation.cpp`.
> - Link style: repo-relative markdown links to concrete files only.
> - Diagram conventions: GitHub-renderable Mermaid only.
> - Maturity labels: `Frozen`, `Stable`, `Experimental`, `Stubbed`.

## Purpose and Responsibilities

Expose T81's policy, storage, and execution surfaces to coding agents through a native C++ JSON-RPC 2.0 MCP server, a PreToolUse hook bridge, and offline receipt tooling. The server has no Python runtime dependency.

## Principal Data Structures and Interfaces

- MCP server and `t81 hook eval`  
  [`cli/cli/core/mcp_server.cpp`](../../../cli/cli/core/mcp_server.cpp)
- JSON parsing, path jail and atomic I/O, policy evaluation, and TISC subgraph verification  
  [`cli/cli/core/mcp_internal/mcp_json.cpp`](../../../cli/cli/core/mcp_internal/mcp_json.cpp), [`mcp_io_jail.cpp`](../../../cli/cli/core/mcp_internal/mcp_io_jail.cpp), [`mcp_policy_eval.cpp`](../../../cli/cli/core/mcp_internal/mcp_policy_eval.cpp), [`mcp_tisc_subgraph.cpp`](../../../cli/cli/core/mcp_internal/mcp_tisc_subgraph.cpp), [`mcp_tool_docs.cpp`](../../../cli/cli/core/mcp_internal/mcp_tool_docs.cpp)
- Receipt inspection, quarantine resolution, capability elevation, and offline verification  
  [`cli/cli/core/cmd_receipt.cpp`](../../../cli/cli/core/cmd_receipt.cpp), [`cli/cli/core/cmd_receipt_elevation.cpp`](../../../cli/cli/core/cmd_receipt_elevation.cpp)
- Ed25519 receipt sealing  
  [`runtime/src/crypto/ed25519_bundle.cpp`](../../../runtime/src/crypto/ed25519_bundle.cpp)
- Local model intake and opt-in governed inference adapters (default OFF)  
  [`cli/cli/core/cmd_model_resolve_hf.cpp`](../../../cli/cli/core/cmd_model_resolve_hf.cpp), [`cli/model/llama_cpp_adapter.cpp`](../../../cli/model/llama_cpp_adapter.cpp), [`cli/model/onnx_runtime_adapter.cpp`](../../../cli/model/onnx_runtime_adapter.cpp)

## Tool Surface

`t81 mcp serve` exposes 17 tools:

| Group | Tools |
| :--- | :--- |
| Governance and receipts | `t81.session_bootstrap`, `t81.policy_validate`, `t81.policy_preflight`, `t81.policy_test`, `t81.get_effective_policy`, `t81.gate_check`, `t81.canonfs_fsck`, `t81.determinism_hash`, `t81.receipt_inspect` |
| Atomic transactions | `t81.tx_begin`, `t81.tx_commit`, `t81.tx_abort` |
| Subgraphs and Dual-Rail | `t81.verify_subgraph`, `t81.run_subgraph`, `t81.diff_check`, `t81.memory_search`, `t81.adapter_apply` |

## Transaction Flow

```mermaid
flowchart TD
    C[Agent or McpClient] --> S[t81 mcp serve]
    S --> J[Path jail under --root]
    J --> B[t81.tx_begin]
    B --> M[t81.tx_commit]
    M --> P{Axion .apl rules}
    P -- +1 --> A[Publish changes]
    P -- 0 --> Q[Quarantine in CanonFS]
    P -- -1 --> D[Deny and roll back]
    A --> R[Ed25519 RFC-00D4 receipt]
    Q --> R
    D --> R
    Q --> H[t81 receipt approve / reject]
```
Diagram source: [`../diagrams/mcp-transaction-flow.mmd`](../diagrams/mcp-transaction-flow.mmd)

## Key Invariants / Guarantees

1. File tools accept paths only inside a `--root` directory after `..` and symlink resolution.
2. `axion_root.apl` cannot be mutated by an agent transaction.
3. `t81.tx_commit` and `t81.run_subgraph` require a policy file.
4. Every `t81.tx_commit` verdict seals a signed RFC-00D4 receipt.
5. `t81 hook eval` exits `0` on Allow and `2` on Defer or Deny. Hosts read the JSON `trit` to distinguish the two blocking outcomes. The opt-in `--trit-exit-codes` flag exits `1` on Deny.
6. The wire envelope and error codes follow accepted `RFC-00D8`. Capability elevation follows accepted `RFC-00D9`.

## Principal Failure Modes and Handling

| Failure mode | Trigger surface | Handling |
| :--- | :--- | :--- |
| Policy root mutation | transaction targets `axion_root.apl` | `ERR_IMMUTABLE_POLICY_ROOT` |
| Hash not admitted | artifact hash outside policy | `ERR_POLICY_HASH_DENIED` |
| Concurrent commit | conflicting transaction | `ERR_TX_CONFLICT` |
| Corrupt store | CanonFS verification fails | `ERR_CANONFS_FSCK_FAILED` |
| Invalid weights | malformed `SBDR1T2D` artifact | `ERR_SBDR1T2D_INVALID` |

## Indeterminate

- The control plane constrains agents that call through it. It does not sandbox a host process that bypasses it.
- `DpeMcpCoordinator` in `runtime/src/provider/` is covered by a unit test and is not on the MCP server call path.

## Evidence

- [`cli/cli/core/mcp_server.cpp`](../../../cli/cli/core/mcp_server.cpp)
- [`cli/cli/core/mcp_internal/mcp_policy_eval.cpp`](../../../cli/cli/core/mcp_internal/mcp_policy_eval.cpp)
- [`cli/cli/core/cmd_receipt.cpp`](../../../cli/cli/core/cmd_receipt.cpp)
- [`cli/cli/core/cmd_receipt_elevation.cpp`](../../../cli/cli/core/cmd_receipt_elevation.cpp)
- [`runtime/src/crypto/ed25519_bundle.cpp`](../../../runtime/src/crypto/ed25519_bundle.cpp)
- [`spec/rfcs/RFC-00D8-mcp-compact-envelope.md`](../../../spec/rfcs/RFC-00D8-mcp-compact-envelope.md)
- [`spec/rfcs/RFC-00D9-receipt-backed-capability-elevation.md`](../../../spec/rfcs/RFC-00D9-receipt-backed-capability-elevation.md)
- [`spec/formal/TernaryOSTransactions.tla`](../../../spec/formal/TernaryOSTransactions.tla)
- [`docs/governance/SUBSTRATE_CONTRACTS.json`](../../governance/SUBSTRATE_CONTRACTS.json)
- [`examples/research/agent-receipt-sidecar/test_native_mcp.py`](../../../examples/research/agent-receipt-sidecar/test_native_mcp.py)
- [`tests/python/test_substrate_contracts.py`](../../../tests/python/test_substrate_contracts.py)
- [`tests/cpp/dpe_mcp_unification_test.cpp`](../../../tests/cpp/dpe_mcp_unification_test.cpp)

## Acceptance Criteria

- Every behavioral claim maps to at least one item in **Evidence**.
- The tool list matches `t81 help mcp`.
- Receipt integrity is not presented as proof of provenance truth.
