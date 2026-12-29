# tests

Regression and conformance proof layer for T81.

## Layout
- `tests/cpp/`: primary C++ suite (VM, frontend, TISC, Axion, CanonFS, CLI, MCP, receipts, numerics)
- `tests/ci/`: unit tests for CI policy scripts
- `tests/python/`: Python SDK, MCP client, CLI, and repository validation tests
- `tests/determinism/`: determinism gate tests
- `tests/fuzz/`: libFuzzer targets and corpora
- `tests/e2e/`: end-to-end workflow tests
- `tests/qemu/`: QEMU boot verification tests
- `tests/research_commons/`: Research Commons tests
- `tests/vm/`: VM regime dispatch test
- `tests/lang/`, `tests/stress/`: T81Lang inputs
- `tests/corpus/`: deterministic regression corpus
- `tests/fixtures/`: deterministic fixture inputs (including repro-hash fixtures)
- `tests/harness/`: auxiliary canonical vectors and harness assets

## Expectations
- Every behavior change in `runtime/`, `cli/`, `sdk/`, or `include/t81/` should include tests.
- Determinism-sensitive changes should include reproducibility coverage.
- Prefer explicit runtime checks over raw `assert` in standalone test binaries.

## Common runs
```bash
ctest --test-dir build --output-on-failure
ctest --test-dir build --output-on-failure -R "(axion|jit|determinism|cli|mcp)"
python3 -m pytest tests/python/test_mcp_client.py
```
