# Agent Airlock + Offline CI Receipt Verification

This example demonstrates a drop-in **three-valued (`+1 / 0 / -1`) agent airlock** using `t81 mcp init`, the pure-Python `t81.McpClient`, and offline `RFC-00D4` Ed25519 forensic bundle verification.

## Run Locally

```bash
python3 examples/agent-airlock-ci/run_agent_airlock.py
```

What it does:
1. Scaffolds `axion_root.apl` via `t81 mcp init --root <tmp>`.
2. Uses `t81.McpClient` (`tx_begin(isolated=True)` → `tx_commit`) to propose an agent edit to `.github/workflows/deploy.yml`.
3. Confirms `Axion` returns **`trit=0` (`Defer`)**, freezes the candidate bytes into `CanonFS` quarantine, and leaves the live workflow file untouched.
4. Exports a self-contained forensic bundle using `commit["receipt_canonfs_ref"]` (`t81 receipt export`) and verifies it offline (`t81 receipt inspect --bundle`).

## Drop-In GitHub Actions Receipt Verification Step

Verify exported agent receipt bundles offline in CI (zero network calls, fail-closed on tampering or invalid Ed25519 signatures):

```yaml
- name: Verify T81 agent receipt bundle offline
  run: |
    t81 receipt inspect --bundle ./forensic_bundle --json
```

> **Note:** Cryptographic receipt verification proves integrity and authenticity of the recorded policy evaluation; `Axion` policy rules (`axion_root.apl`) govern authorization.
