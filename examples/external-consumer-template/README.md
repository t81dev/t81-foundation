# T81 External Consumer Repository Template (`v3.3+` / `v4.x` Boundary)

Minimal starter template showing how an **independent repository** builds *on top of* `t81-foundation` without modifying T81's frozen core (`TISC v1.9.0`, `include/t81/`):

- **`pyproject.toml`:** Declares `t81>=4.0.0,<5.0.0` as an external dependency.
- **`axion_root.apl`:** Repository-local fail-closed Axion policy with `crypto-epoch:quarantine-classical`.
- **`verify_substrate.py`:** Contract check for `t81.doctor.v1` and envelope quarantine (`trit=0`, exit `2`).
- **`agent_golden_loop.py`:** Designed-for-AI path: preflight deny → isolated commit on `src/**` → receipt inspect, plus a non-promoted Plane 2 security-monitor tighten check.

## Quick Start

```bash
pip install "t81>=4.0.0,<5.0.0"
python3 verify_substrate.py
```

Agent golden loop (requires a native `t81` binary via `PATH` or `T81_BIN`):

```bash
export T81_BIN=/path/to/t81   # or rely on t81.cli_path()
python3 agent_golden_loop.py
```

For MCP vs SDK-only boundaries, see `docs/architecture/AGENT_SURFACE.md` in `t81-foundation`.
For contract definitions, see `docs/governance/SUBSTRATE_CONTRACTS.json`.
