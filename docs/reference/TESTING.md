# Testing Strategy

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Testing Strategy](#testing-strategy)
  - [1. Testing Taxonomy](#1-testing-taxonomy)
  - [2. Coverage Position](#2-coverage-position)
  - [3. CI Matrix](#3-ci-matrix)

<!-- T81-TOC:END -->


> **Source of Truth:** This document defines the **testing taxonomy and coverage expectations**.

**Last Updated:** December 29, 2026 (`v4.0.0`)

## 1. Testing Taxonomy

We categorize tests by their architectural scope and verification goal.

| Type | Directory | Goal | Example |
| :--- | :--- | :--- | :--- |
| **Unit Tests** | `tests/cpp/` | Verify individual class/function correctness. | `tests/cpp/test_T81BigInt_mod.cpp` |
| **Property Tests** | `tests/cpp/` | Verify mathematical invariants (e.g., ring properties). | `tests/cpp/bigint_properties_test.cpp` |
| **Integration Tests** | `tests/cpp/` | Verify subsystem interaction (CLI -> VM). | `tests/cpp/cli_debugger_test.cpp` |
| **Spec Conformance** | `tests/cpp/`, `spec/conformance/` | Verify adherence to normative spec behavior. | `tests/cpp/t81lang_conformance_baseline_test.cpp` |
| **Control Plane and Receipts** | `tests/cpp/`, `tests/python/` | Verify MCP, CanonFS interchange, and receipt behavior. | `tests/cpp/ed25519_bundle_test.cpp`, `tests/python/test_mcp_client.py` |
| **Python SDK** | `tests/python/` | Verify SDK bindings and the installed wheel. | `tests/python/test_bindings.py`, `tests/python/test_installed_sdk.py` |
| **CI Policy Scripts** | `tests/ci/` | Verify the repository's CI and governance checks. | `tests/ci/test_status_anchor_sync.py` |
| **Determinism Gates** | `tests/determinism/`, `scripts/ci/` | Verify bit-exact reproducibility across environments. | `scripts/ci/t81lang_repro_gate.py` |
| **Fuzz Tests** | `tests/cpp/`, `tests/fuzz/` | Discover edge cases via random input generation. | `tests/cpp/frontend_fuzz_test.cpp`, `tests/fuzz/fuzz_mcp_jsonrpc.cpp` |
| **Resource Guardrails** | `tests/cpp/` | Verify bounded resource usage (memory/time). | `tests/cpp/bigint_allocation_guardrail_test.cpp` |
| **End-to-End** | `tests/e2e/` | Verify multi-step workflows. | `tests/e2e/test_native_ternary_inference.py` |
| **Formal Verification** | `spec/formal/` | Model-check transaction and capability protocols. | `spec/formal/TernaryOSTransactions.tla` |

## 2. Coverage Position

T81 prioritizes **Semantic Coverage** over raw Line Coverage.

- **Critical:** All Axion policy boundaries, VM opcode dispatch, and canonical serialization paths MUST be covered.
- **Critical:** Determinism gates MUST pass on all supported platforms.
- **High:** Public API surface (`include/t81/`) should have usage examples in tests.
- **High:** MCP tools and receipt verification should have positive and negative tests.

We do not currently enforce a strict % line coverage metric in CI. Known gaps are tracked in `docs/status/IMPLEMENTATION_MATRIX.md` and `docs/status/HARDENING_BACKLOG.md`.

## 3. CI Matrix

Our Continuous Integration pipeline (`.github/workflows/ci.yml`) validates the following matrix on every PR:

| OS | Compiler | Purpose |
| :--- | :--- | :--- |
| **Ubuntu 24.04** | GCC 14 | Primary Linux build & unit tests. |
| **Ubuntu 24.04** | Clang 18 | Primary Linux build & **Determinism Gate**. |
| **Ubuntu 24.04 (ARM64)** | Clang 18 | Cross-architecture **Determinism Gate**. |
| **macOS 15 (ARM64)** | Apple Clang | macOS build compatibility. |
| **macOS 15 (x86_64)** | GCC 14 | Intel macOS support. |
| **Windows** | MSVC | Windows build compatibility. |
| **Windows** | clang-cl | Windows build compatibility. |

Additionally, we run:
- **Sanitizers:** ASan / UBSan (Clang 18) and TSan for DPE, CanonFS, and MCP.
- **Static Analysis:** `clang-tidy-18`.
- **Fuzzing:** `libFuzzer` targets for the parser, VM, and MCP.
- **Formatting:** `clang-format-18`.

See `docs/reference/ci.md` for the full workflow list.
