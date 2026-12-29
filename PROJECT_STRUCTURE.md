# T81 Foundation — Project Structure

Top-level layout is guarded by [`scripts/governance/check_root_structure.py`](scripts/governance/check_root_structure.py) (`12` primary directories).

## Core Runtime, CLI & SDK
- [`include/t81/`](include/t81/) — Frozen public C++ headers (`PUBLIC_API_LOCK.json` `v4.0.0`, never moved)
- [`runtime/`](runtime/) — Core C++ libraries (`vm/`, `kernel/`, `fs/`, `isa/`, `codec/`, `crypto/`, `lang/`, `drivers/`, `inference/`, `src/`)
- [`cli/`](cli/) — Native C++ `t81` binary, 17-tool MCP server (`t81 mcp init`/`serve`), `t81 hook eval`, `t81 receipt inspect`/`diff`/`approve`/`reject`/`export`/`verify-packet`, and TUI
- [`sdk/`](sdk/) — Python SDK (`sdk/python/t81/`: `McpClient`, `DEC-004` Plane 2 `AdvisoryProposer`, `DifficultyRouter`, `eval_compare`, `crypto_agility`, native bindings)

## Specs, Tests & Examples
- [`spec/`](spec/) — Frozen `TISC v1.9.0`, accepted RFCs (`RFC-00D1`, `RFC-00D4`, `RFC-00D6`, `RFC-00D8`, `RFC-00D9`, `RFC-00E1`, `RFC-0030`), `spec/contracts/`, `spec/conformance/`, and `spec/formal/`
- [`tests/`](tests/) — C++ unit/contract/fuzz/TSan suites, cross-platform Windows/POSIX CLI parity tests, Python SDK tests, and QEMU verification
- [`examples/`](examples/) — Curated runnable examples (`examples/agent-airlock-ci/`, `examples/cost-to-outcome-frontier/`, stranger proof, and research labs)

## Docs, Research & Historical Archives
- [`docs/`](docs/) — Active quickstart ([`docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md`](docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md)), architecture, governance, and AI continuity (`docs/ai-context/`)
- [`research/`](research/) — Empirical harnesses (`experiments/`), `benchmarks/`, opt-in `experimental/`, and freestanding `ternaryos/`
- [`archive/`](archive/) — Cordoned historical bulk (`archive/legacy/` and `archive/records/`)

## Build, CI & Root Files
- [`cmake/`](cmake/) — Modular CMake helpers, sanitizer options (`ASan`/`UBSan`/`TSan`), and `CMakeDoxyfile.in`
- [`scripts/`](scripts/) — CI gates, governance hygiene, and installers (`scripts/install/install.{sh,ps1}`)
- [`.github/`](.github/), [`.devcontainer/`](.devcontainer/), [`third_party/`](third_party/) — CI/release workflows, devcontainer, and vendored dependencies
- **Root files:** `README.md`, `index.html`, `_config.yml`, `README.{es,pt-BR,ru,zh-CN}.md` (GitHub Pages `/` + `MULTILINGUAL_POLICY.md`), `AGENTS.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `LICENSE`, `PROJECT_STRUCTURE.md`, `SUPPORT_TAXONOMY.md`, `CMakeLists.txt`, `CMakePresets.json`, `pyproject.toml`, `Dockerfile`.
