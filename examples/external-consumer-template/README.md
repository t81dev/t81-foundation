# T81 External Consumer Repository Template (`v4.x` Boundary)

Minimal starter showing how an **independent repository** builds *on top of* `t81-foundation` without modifying T81's frozen core (`TISC v1.9.0`, `include/t81/`):

- **`pyproject.toml`:** Declares `t81>=4.0.0,<5.0.0` as an external dependency.
- **`axion_root.apl`:** Fail-closed airlock policy matching `examples/agent-airlock-kit/` (path + command rules).
- **`verify_substrate.py`:** Preflight for doctor smoke, classical-envelope quarantine, and `t81 hook eval` on `git push*`.
- **`agent_golden_loop.py`:** Designed-for-AI path: preflight deny → isolated commit on `src/**` → receipt inspect, plus a non-promoted Plane 2 security-monitor tighten check.

This is the intended ecosystem path: consume the substrate contracts; do not widen `t81-foundation`.

Live sibling starter: [t81dev/t81-airlock-consumer](https://github.com/t81dev/t81-airlock-consumer) (one-job PyPI smoke CI).

## Canonical consumer surface

| Goal | Command |
|---|---|
| Bootstrap airlock | `t81 mcp init --root .` (or copy `axion_root.apl`) |
| PreToolUse gate | `t81 hook eval --policy axion_root.apl --root . --json` |
| Offline custody | `t81 receipt inspect` / `verify-envelope` / `verify-packet` |
| Substrate smoke | `python3 verify_substrate.py` |

Airlock policies are path/command dialects. Bounded AI tasks (`t81 ai task *-fixed`) need a separate model-admit policy with `(allowed-ternary-model-hashes [...])`.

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

Point `T81_BIN` at a local `build/t81` when developing against an unreleased CLI.

For machine-readable contracts, see `docs/governance/SUBSTRATE_CONTRACTS.json` in `t81-foundation`.
For MCP vs SDK-only boundaries, see `docs/architecture/AGENT_SURFACE.md` in `t81-foundation`.
