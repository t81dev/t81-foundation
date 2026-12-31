# T81 Agent Sidecar Quickstart (5-to-15 Minute Setup)

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 Agent Sidecar Quickstart (5-to-15 Minute Setup)](#t81-agent-sidecar-quickstart-5-to-15-minute-setup)
  - [1. Install the Python SDK](#1-install-the-python-sdk)
  - [2. Bootstrap the Native MCP Airlock in One Command (`t81 mcp init`)](#2-bootstrap-the-native-mcp-airlock-in-one-command-`t81-mcp-init`)
- [PyPI 4.0.0 wheel](#pypi-400-wheel)
- [Source build](#source-build)
    - [Or Drive It Directly from Python (`t81.McpClient`)](#or-drive-it-directly-from-python-`t81mcpclient`)
- [Create the sample files this example uses. t81.tx_begin needs an existing file.](#create-the-sample-files-this-example-uses-t81tx_begin-needs-an-existing-file)
  - [3. Inspect, Resolve & Offline-Verify a `trit=0` Quarantine Receipt](#3-inspect-resolve-&-offline-verify-a-`trit=0`-quarantine-receipt)
- [Inspect pending quarantine receipts in the CanonFS ledger](#inspect-pending-quarantine-receipts-in-the-canonfs-ledger)
- [Review a quarantined diff + agent justification in 5 seconds](#review-a-quarantined-diff-+-agent-justification-in-5-seconds)
- [Approve or reject a quarantined action with Ed25519 custody & CAS drift check](#approve-or-reject-a-quarantined-action-with-ed25519-custody-&-cas-drift-check)
- [Or wire into Claude Code / Cursor PreToolUse hooks (files + shell commands)](#or-wire-into-claude-code--cursor-pretooluse-hooks-files-+-shell-commands)
- [process exit 2 (block); JSON trit=0 decision=ask for git push*](#process-exit-2-block-json-trit=0-decision=ask-for-git-push*)
- [Export a self-contained forensic bundle and verify it completely offline (e.g., in CI)](#export-a-self-contained-forensic-bundle-and-verify-it-completely-offline-eg-in-ci)
  - [4. Run the Second-Frontier Substitution & Crypto-Agility Checks](#4-run-the-second-frontier-substitution-&-crypto-agility-checks)
- [Compare a frontier baseline against a deterministic/local-small candidate](#compare-a-frontier-baseline-against-a-deterministiclocal-small-candidate)
- [Under quarantine-classical, Ed25519-only receipts return trit=0 (quarantine)](#under-quarantine-classical-ed25519-only-receipts-return-trit=0-quarantine)
  - [Further Reading](#further-reading)

<!-- T81-TOC:END -->


Use T81 as a compact (`5.48 MB` binary, `3.38 MiB` daemon RSS, `298 µs` `p99` policy latency per `H07`), deterministic, fail-closed control plane in front of coding or enterprise AI agents on macOS, Linux, or Windows.

> **Important Security Distinction:**
> - **`Axion` policy authorization (`{-1, 0, +1}`)** decides *whether* an action is permitted (`+1`), quarantined for human/operator review (`0`), or denied before side effects (`-1`).
> - **`RFC-00D4` Ed25519 receipts & `CanonFS` `SHA3-512` hashes** establish **cryptographic authenticity and tamper-evident integrity** of what was evaluated and recorded—they do *not* by themselves grant policy authorization or prove the semantic truth of external inputs.
> - T81's proven strengths on binary hosts are fail-closed pre-side-effect gating, deterministic replay/receipts, and compact footprint—not general CPU ternary arithmetic speed (where negative benchmarks are documented in `docs/ROADMAP.md`).

## 1. Install the Python SDK

```bash
pip install t81==4.1.0
```

## 2. Bootstrap the Native MCP Airlock in One Command (`t81 mcp init`)

Wheels built from `main` install a `t81` command that runs the bundled native CLI, and `python -m t81` does the same. The `4.0.0` wheel on PyPI predates that command. With `4.0.0`, or with a source build, put the binary on `PATH` first:

```bash
# PyPI 4.0.0 wheel
export PATH="$(python -c 'import t81; print(t81.cli_path().parent)'):$PATH"
# Source build
export PATH="$PWD/build:$PATH"
```

Then scaffold `axion_root.apl` and print a ready-to-paste `mcpServers` config. You can also build the binary from source with `cmake --build build --target t81 -j4`.

```bash
t81 mcp init --root .
```

This creates a starter `axion_root.apl` matching `examples/agent-airlock-kit/` (fail-closed unmatched commands; allow `src/**`/`tests/**`/`docs/**`; defer `config/**` and `.github/**`; deny secrets/`.pem`/`.env`; `git push*` defers; `rm -rf *` and `curl *` deny). Existing policy is kept unless `--force` is passed. It also prints the `mcpServers` JSON for `t81 mcp serve --root <workspace>` (17 native tools, all supporting `compact: true`).

That starter is an **airlock** policy (path and command `require-axion-event` reasons). It is not a **model-admit** policy. `t81 ai task classify-fixed` / `answer-fixed` / `route-fixed` / `assess-fixed` still need `--mode strict_deterministic` and `(allowed-ternary-model-hashes ["sha3-512:..."])` plus the task marker. `t81 axion explain` reports `profile=airlock` for the starter (not a tensor-hash violation).

`t81 hook eval` exits `0` on Allow and `2` on both Defer and Deny (Claude PreToolUse). Read JSON `trit` / `decision` to tell ask from deny, or pass `--trit-exit-codes` in scripts to get `2` on Defer and `1` on Deny.

- `PathJail` restricts all file reads/writes strictly within `--root`.
- `Axion` evaluates `{-1, 0, +1}` policy rules before any side effect (`-1` deny, `0` quarantine, `+1` allow).
- Every `t81.tx_commit` returns `receipt_canonfs_ref` (and `quarantine_canonfs_ref` on `trit=0`) backed by an offline-verifiable `RFC-00D4` Ed25519 receipt.

### Or Drive It Directly from Python (`t81.McpClient`)

```python
from pathlib import Path
import t81

# Create the sample files this example uses. t81.tx_begin needs an existing file.
for name, body in (("src/app.py", "x = 1\n"), ("config/prod.json", '{"limit": 10}\n')):
    sample = Path(name)
    sample.parent.mkdir(parents=True, exist_ok=True)
    if not sample.exists():
        sample.write_text(body)

with t81.McpClient(".") as client:
    boot = client.session_bootstrap(".")          # policy + ledger + pending_quarantines on turn 1
    tx = client.tx_begin(target_path="config/prod.json", backup_dir=".bk", isolated=True)
    Path(tx["staging_path"]).write_text('{"limit": 42}\n')
    commit = client.tx_commit(tx_id=tx["tx_id"], policy_path="axion_root.apl")
    # commit["trit"] == 0 (Defer), commit["quarantine_canonfs_ref"], commit["receipt_canonfs_ref"]
    summary = client.receipt_inspect()            # read-only Ed25519 & quarantine verification
```

## 3. Inspect, Resolve & Offline-Verify a `trit=0` Quarantine Receipt

```bash
# Inspect pending quarantine receipts in the CanonFS ledger
t81 receipt inspect --ledger .t81_receipt_ledger --json

# Review a quarantined diff + agent justification in 5 seconds
t81 receipt diff    --quarantine <64-hex-ref> --root . --ledger .t81_receipt_ledger

# Approve or reject a quarantined action with Ed25519 custody & CAS drift check
t81 receipt approve --quarantine <64-hex-ref> --root . --ledger .t81_receipt_ledger --json
t81 receipt reject  --quarantine <64-hex-ref> --ledger .t81_receipt_ledger --json

# Or wire into Claude Code / Cursor PreToolUse hooks (files + shell commands)
echo '{"tool_input":{"command":"git push origin main"}}' | \
  t81 hook eval --policy axion_root.apl --root . --json
# process exit 2 (block); JSON trit=0 decision=ask for git push*

# Export a self-contained forensic bundle and verify it completely offline (e.g., in CI)
t81 receipt export --receipt <64-hex-receipt-ref> --out ./forensic_bundle --ledger .t81_receipt_ledger --json
t81 receipt inspect --bundle ./forensic_bundle --json
```

See [examples/agent-airlock-ci/](../../../examples/agent-airlock-ci/) for a runnable end-to-end script and copy-paste GitHub Actions receipt-verification workflow.

## 4. Run the Second-Frontier Substitution & Crypto-Agility Checks

```bash
# Compare a frontier baseline against a deterministic/local-small candidate
python3 examples/cost-to-outcome-frontier/demo_substitution.py
```

```python
from t81.crypto_agility import CryptoEpochPolicy, SignatureEnvelope

env = SignatureEnvelope.from_legacy_ed25519(
    payload_sha3_512="sha3-512:" + "a" * 128,
    key_id="k-ed25519-1",
    sig_b64="AAAA",
    ed25519_verified=True,
)
# Under quarantine-classical, Ed25519-only receipts return trit=0 (quarantine)
verdict = CryptoEpochPolicy("quarantine-classical").evaluate(env)
assert verdict.verdict_trit == 0
```

## Further Reading

- [CISA Cyber Defense Analyst Guide (Work Role 511)](CYBER_DEFENSE_ANALYST_GUIDE.md) & [Runnable Analyst Workbench](../../../examples/cyber-defense-analyst/README.md)
- [OS-Independent Control-Plane Substrate](../../architecture/OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md)
- [RFC-00D4-PQC Crypto-Agility Addendum](../../research/proposals/RFC-00D4-PQC-crypto-agility-addendum.md)
- [T81 Handoff](../../HANDOFF.md)
