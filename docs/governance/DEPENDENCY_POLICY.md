# Third-Party Dependency & Hygiene Policy

**Last Updated:** 2026-12-30 (`v4.1.0`)

## 1. Principles
*   **Containment**: All third-party code must be isolated from canonical source.
*   **Reproducibility**: Builds must be offline-capable and bit-exact reproducible.
*   **Licensing**: No GPL/AGPL dependencies in the core. MIT/Apache-2.0/BSD preferred.

## 2. C++ Dependency Management
We utilize CMake's `FetchContent` or `git submodule` for C++ dependencies to ensure version pinning.

### Approved Dependencies
| Library | Usage | Mechanism | Version Policy |
| :--- | :--- | :--- | :--- |
| `asio` | Networking | FetchContent | Pinned Tag (e.g., `asio-1-30-2`) |
| `pybind11` | Python Bindings | System/Submodule | Compatible Range |
| `Google Benchmark` | Benchmarking | Submodule | Pinned SHA |
| `GTest` | Testing | Submodule | Pinned SHA |

### Integration Guidelines
*   **Do not vendor headers directly** into `include/t81` unless absolutely necessary for a header-only library that cannot be fetched (e.g., extremely small single-file libs).
*   **Wrap external types**: Do not expose third-party types (e.g., `asio::io_context`) in the public T81 C++ API. Use the Pimpl idiom or type erasure.

## 3. Node/JS Dependency Management
`package.json` is currently used for documentation and tooling only.

*   **Lockfiles**: `package-lock.json` must be committed.
*   **DevDependencies**: All build/doc tools must be in `devDependencies`.
*   **No Runtime JS**: The core T81 runtime does not depend on Node.js.

## 4. Artifact Containment
*   **Build Outputs**: All build artifacts must be directed to `build/` or `dist/` and ignored via `.gitignore`.
*   **Generated Code**: If code is generated (e.g., from `generate_dummy_safetensors.cpp`), it must be clearly marked and reproducible.

## 5. Active Hygiene Controls (`v4.1.0`)
1.  **Dependency Firewall:** Enforced in CI via `scripts/architecture/check_dependency_firewall.py` (0 waivers, 0 violations) and [`docs/architecture/DEPENDENCY_FIREWALL.md`](../architecture/DEPENDENCY_FIREWALL.md).
2.  **Opt-In External Runners:** `T81_ENABLE_LLAMA_CPP` and `T81_ENABLE_ONNX_RUNTIME` remain `OFF` by default; commit pins are tracked in [`EXTERNAL_DEPENDENCY_PINS.md`](EXTERNAL_DEPENDENCY_PINS.md).
3.  **GitHub Actions & Vulnerability Scanning:** All GitHub Actions are SHA-pinned and Dependabot is enabled for the repository.
