# Developer Guide

This directory contains documentation for developers contributing to the T81 Foundation (`v4.0.0`).

## Structure

- **building/** - Build system, dependencies, and compilation
- **contributing/** - Contribution guidelines and feature development
- **internals/** - Internal architecture and implementation details
- **tools/** - Development tools, debugging, and benchmarks

## Getting Started

Developers should start with [CONTRIBUTING.md](../../CONTRIBUTING.md) and [docs/HANDOFF.md](../HANDOFF.md), then read [contributing/adding-a-language-feature.md](contributing/adding-a-language-feature.md) for an example development workflow.

## Build Requirements

See [INSTALL.md](../user-guide/quickstart/INSTALL.md) and [building/CONSUMING_T81_CMAKE.md](building/CONSUMING_T81_CMAKE.md) for build system information.

## MCP Control Plane and Receipts

- [`cli/cli/core/mcp_server.cpp`](../../cli/cli/core/mcp_server.cpp) implements the 17-tool native MCP server. Its helpers live in [`cli/cli/core/mcp_internal/`](../../cli/cli/core/mcp_internal/).
- [`cli/cli/core/main.cpp`](../../cli/cli/core/main.cpp) dispatches `t81 mcp` and `t81 hook eval`.
- [`cli/cli/core/cmd_receipt.cpp`](../../cli/cli/core/cmd_receipt.cpp) and [`cli/cli/core/cmd_receipt_elevation.cpp`](../../cli/cli/core/cmd_receipt_elevation.cpp) implement `t81 receipt`.
- [`runtime/src/crypto/ed25519_bundle.cpp`](../../runtime/src/crypto/ed25519_bundle.cpp) seals and verifies Ed25519 receipt bundles.
- [`sdk/python/t81/mcp_client.py`](../../sdk/python/t81/mcp_client.py) is the Python client for the MCP server.

When changing these surfaces, update `cli/cli/core/help_text.cpp`, the [CLI user manual](../user-guide/reference/cli-user-manual.md), and the related tests (`tests/cpp/cli_contract_test.cpp`, `tests/cpp/ed25519_bundle_test.cpp`, `tests/python/test_mcp_client.py`). The architecture is described in [mcp-control-plane.md](../architecture/layers/mcp-control-plane.md).

## Navigation

For the full project documentation, see the main [../README.md](../README.md).
