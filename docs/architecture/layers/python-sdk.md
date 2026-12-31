# Python SDK Layer

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Python SDK Layer](#python-sdk-layer)
  - [Purpose and Responsibilities](#purpose-and-responsibilities)
  - [Principal Data Structures and Interfaces](#principal-data-structures-and-interfaces)
  - [Structural View](#structural-view)
  - [Key Invariants / Guarantees](#key-invariants--guarantees)
  - [Principal Failure Modes and Handling](#principal-failure-modes-and-handling)
  - [Indeterminate](#indeterminate)
  - [Evidence](#evidence)
  - [Acceptance Criteria](#acceptance-criteria)

<!-- T81-TOC:END -->


Status: Active  
Last Verified (UTC): 2026-12-30  
Maturity: `Stable` (bounded)

> **Architecture File Style Guide**
> - Terminology mapping: "Python package" -> `sdk/python/t81/`; "Native bindings" -> `runtime/lang/python/t81_python.cpp`.
> - Link style: repo-relative markdown links to concrete files only.
> - Diagram conventions: GitHub-renderable Mermaid only.
> - Maturity labels: `Frozen`, `Stable`, `Experimental`, `Stubbed`.

## Purpose and Responsibilities

Provide the `t81` Python package (`t81==4.0.0`, CPython 3.9–3.14). It combines native bindings for the runtime with pure-Python clients for the control plane.

## Principal Data Structures and Interfaces

- Package entry point and `cli_path()`  
  [`sdk/python/t81/__init__.py`](../../../sdk/python/t81/__init__.py)
- `_t81` pybind11 extension  
  [`runtime/lang/python/t81_python.cpp`](../../../runtime/lang/python/t81_python.cpp)
- Packaging and wheel builds  
  [`pyproject.toml`](../../../pyproject.toml), [`.github/workflows/python-wheels.yml`](../../../.github/workflows/python-wheels.yml)

| Module | Role |
| :--- | :--- |
| `__main__` | `t81` console script and `python -m t81`, which forward to the bundled native CLI |
| `mcp_client` | `McpClient`, a stdio client for `t81 mcp serve` (supports `--ternaryos-policy` forwarding) |
| `advisory` | `AdvisoryProposer`, which routes external proposers through MCP transactions |
| `eval_compare` | `CostOutcomeRecord`, `compare_providers`, and `DifficultyRouter` |
| `base81_resolver` | Narrow RFC-00D0 service descriptor and deterministic resolver seed |
| `crypto_agility` | `SignatureEnvelope`, `CryptoEpochPolicy`, and the OpenSSL-backed `OpenSslPqcBackend` |
| `federated_handoff` | Offline-verifiable `t81.federated-handoff.v1` bundles |
| `inspector` | `t81-inspect` receipt inspector |
| `discrete_process` | Pure-Python Dual-Rail `(P, N)` integer accumulation reference for small fixtures |
| `tisc_codegen` | `TiscGraphCompiler` verify-and-repair tooling |

## Structural View

```mermaid
flowchart TD
    APP[Python application] --> PKG[t81 package]
    PKG --> EXT[_t81 extension]
    EXT --> RT[Runtime libraries]
    PKG --> MC[McpClient]
    MC --> CLI[t81 mcp serve]
    PKG --> PURE[Pure-Python helpers]
```
Diagram source: [`../diagrams/python-sdk-structure.mmd`](../diagrams/python-sdk-structure.mmd)

## Key Invariants / Guarantees

1. The package version matches `PUBLIC_API_LOCK.json` and `SUBSTRATE_CONTRACTS.json`.
2. `cli_path()` resolves the native binary from `T81_BIN`, the bundled `t81/bin/t81`, a repository `build/t81`, and then `PATH`.
3. `McpClient` works without the compiled `_t81` extension. Native numeric, compiler, VM, and CanonFS bindings need that extension.
4. The exports listed in `SUBSTRATE_CONTRACTS.json` are checked by `tests/python/test_substrate_contracts.py`.

## Principal Failure Modes and Handling

| Failure mode | Trigger surface | Handling |
| :--- | :--- | :--- |
| Missing native binary | `cli_path()` finds no `t81` | `FileNotFoundError` |
| MCP error | JSON-RPC error response | `McpRpcError` |
| Missing extension | source tree without `_t81` | pure-Python modules still import |

## Indeterminate

- `base81_resolver` and `crypto_agility` follow draft proposals. Their presence in the SDK does not accept those proposals.
- `AdvisoryProposer` is a routing helper. Horizon D neural helpers remain planned under `DEC-004`.

## Evidence

- [`pyproject.toml`](../../../pyproject.toml)
- [`sdk/python/t81/__init__.py`](../../../sdk/python/t81/__init__.py)
- [`sdk/python/t81/mcp_client.py`](../../../sdk/python/t81/mcp_client.py)
- [`runtime/lang/python/t81_python.cpp`](../../../runtime/lang/python/t81_python.cpp)
- [`docs/governance/SUBSTRATE_CONTRACTS.json`](../../governance/SUBSTRATE_CONTRACTS.json)
- [`tests/python/test_substrate_contracts.py`](../../../tests/python/test_substrate_contracts.py)
- [`tests/python/test_mcp_client.py`](../../../tests/python/test_mcp_client.py)
- [`tests/python/test_discrete_process.py`](../../../tests/python/test_discrete_process.py)
- [`tests/python/test_installed_sdk.py`](../../../tests/python/test_installed_sdk.py)

## Acceptance Criteria

- Every behavioral claim maps to at least one item in **Evidence**.
- Draft-backed modules are identified as such.
