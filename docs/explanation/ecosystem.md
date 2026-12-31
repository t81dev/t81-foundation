# Ecosystem and Interoperability

**Last Updated:** 2026-12-30 (`v4.1.0`)

This document outlines the strategy for T81 Foundation's ecosystem boundary and interoperability with external tools and languages. Since `v4.0.0`, the formal separation between the locked substrate in this repository and external ecosystem repositories (`t81>=4.0.0,<5.0.0`) is defined in [`docs/architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md`](../architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md).

## 1. Language Bindings & Control-Plane Interfaces

### Strategy: Preserve Determinism & Fail-Closed Governance

Our primary goal when exposing bindings is to preserve the deterministic and policy-before-side-effect guarantees of the T81 core.

-   **Public C++23 API:** `include/t81/**/*.hpp` locked by [`PUBLIC_API_LOCK.json`](../governance/PUBLIC_API_LOCK.json) (`4.1.0`).
-   **Python SDK (`t81==4.1.0`, CPython 3.9–3.14):** Implemented under `sdk/python/t81/` with native pybind11 bindings (`_t81`), bundled `t81` console script / `python -m t81`, and pure-Python `McpClient`, `AdvisoryProposer`, `eval_compare`, `base81_resolver`, `crypto_agility`, `discrete_process`, and `federated_handoff`.
-   **Language-Agnostic MCP & Hooks:** Any language or coding agent can integrate with zero Python dependency via the 17-tool native C++ MCP server (`t81 mcp serve`, `RFC-00D8`) and `t81 hook eval` (`--trit-exit-codes`).
-   **External Consumer Starter:** [`examples/external-consumer-template/`](../../examples/external-consumer-template/) and [`docs/governance/SUBSTRATE_CONTRACTS.json`](../governance/SUBSTRATE_CONTRACTS.json) (`4.1.0`) define the downstream integration path.

## 2. Runtime Boundary Tooling

### Goal: Strengthen Downstream Integration

We aim to make it easier for downstream consumers (`t81-foundation`, `t81-vm`, `examples`) to build on top of the T81 stack.

-   **`t81-foundation` -> `t81-vm`**: Ensuring strict versioning and ABI compatibility between the core library and the VM runtime.
-   **Example Gallery**: Expanding `examples/` to serve as canonical references for integration patterns.
-   **CLI Improvements**: Enhancing the `t81` CLI to better support scripting and automation in larger pipelines.

## 3. Deterministic Observability

All bindings must expose the Axion trace hooks correctly.

-   **Trace Propagation**: When an external language calls into T81, the resulting operations must be logged to the active Axion trace.
-   **Error Handling**: Mapping T81 exceptions/results to native language constructs while preserving the error codes for deterministic replay.
