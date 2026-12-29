# `tests/python`

Python-based tests and utilities for repo validation.

## Scope
- Python SDK and MCP client tests.
- Tooling checks where Python is the most practical implementation.
- Cross-checks complementing C++ test coverage.

## Running
- Use project test commands documented in root `README.md` and `tests/README.md`.
- `test_installed_sdk.py`, `test_bindings.py`, `test_tensor.py`, and `test_canonfs.py` need an installed `t81` with the native `_t81` extension. The Python Wheels workflow runs them against the source distribution.
- Keep scripts hermetic and deterministic (no network side effects).

## Notes
- Prefer explicit inputs/outputs in tests to keep failures diagnosable.
