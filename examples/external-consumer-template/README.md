# T81 External Consumer Repository Template (`v3.3+` / `v4.x` Boundary)

Minimal starter template showing how an **independent repository** builds *on top of* `t81-foundation` without modifying T81's frozen core (`TISC v1.9.0`, `include/t81/`):

- **`pyproject.toml`:** Declares `t81>=4.0.0,<5.0.0` as an external dependency.
- **`axion_root.apl`:** Repository-local fail-closed Axion policy with `crypto-epoch:quarantine-classical`.
- **`verify_substrate.py`:** Self-contained preflight script verifying that the installed `t81` CLI and Python SDK satisfy T81's locked public contracts (`t81.doctor.v1`, `t81.sig-envelope-verify.v1`, ternary exit codes `0` / `2` / `1`).

## Quick Start

```bash
pip install "t81>=4.0.0,<5.0.0"
python3 verify_substrate.py
```

For full machine-readable contract definitions, see `docs/governance/SUBSTRATE_CONTRACTS.json` in `t81-foundation`.
