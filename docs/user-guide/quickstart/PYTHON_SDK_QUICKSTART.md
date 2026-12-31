# Python SDK quickstart

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Python SDK quickstart](#python-sdk-quickstart)
  - [1. Install the SDK](#1-install-the-sdk)
  - [2. Run and recover a decision](#2-run-and-recover-a-decision)
    - [Verify and retrieve it with the native CLI](#verify-and-retrieve-it-with-the-native-cli)
  - [3. Change the approval threshold and compare](#3-change-the-approval-threshold-and-compare)
  - [4. Add a rule and choose its precedence](#4-add-a-rule-and-choose-its-precedence)
  - [Error semantics](#error-semantics)
  - [5. Drive the MCP server with `McpClient`](#5-drive-the-mcp-server-with-`mcpclient`)
  - [6. Other SDK modules](#6-other-sdk-modules)

<!-- T81-TOC:END -->


Install `t81==4.1.0`, run a small T81Lang decision table, store its canonical
result bytes in CanonFS, and recover them in a fresh Python process. Then use
`t81.McpClient` to talk to the native MCP server. The decision-table example
covers execution and storage. Axion policy enforcement is outside that example's
scope.

## 1. Install the SDK

The SDK supports CPython 3.9–3.14. The wheel bundles the native `t81` CLI, and
`t81.cli_path()` returns its location. Wheels built from `main` also install a
`t81` command that runs that binary. The wheel also includes the compiled
`_t81` extension. A source checkout configured with
`-DT81_BUILD_PYTHON_BINDINGS=OFF` can use `t81.McpClient`, but `t81.BigInt`,
`t81.compile_and_run`, and `t81-stranger-proof` need the wheel or a rebuild
with `-DT81_BUILD_PYTHON_BINDINGS=ON`.

```bash
python3 -m venv .venv-t81
source .venv-t81/bin/activate
python -m pip install t81==4.1.0
```

Get the example script from the repository, or download the copy tagged for
this release:

```bash
curl -fLO https://raw.githubusercontent.com/t81dev/t81-foundation/v4.0.0/examples/python/canonfs_decision_workflow.py
```

## 2. Run and recover a decision

```bash
python canonfs_decision_workflow.py run \
  --store ./canonfs-demo-store \
  --score 75 --risk-flag 0 --approve-threshold 70 \
  --next-approve-threshold 80
```

The first run returns `1` (`approve`). Its JSON output contains the payload and
64-character Python hex digest. The `Read:` line contains a complete command with that
digest. Copy the command after `Read:` and run it. It starts a fresh Python
process and reopens the store from its path. The CLI adds a newline for display.
`CanonDriver.read_object_bytes()` returns the original bytes.

### Verify and retrieve it with the native CLI

The same run emits `cli_handle` and prints `Native verify:` and `Native get:`
commands. `CanonRef.to_cli_handle()` returns the native `sha3-256:<Base-81 hash>`
form. Use `.hex()` and `CanonRef.from_hex()` for Python digest round trips.

Copy the commands after `Native verify:` and `Native get:`. Replace the leading
`t81` with the bundled binary path printed by
`python -c "import t81; print(t81.cli_path())"`, or use a
[native `t81` install](INSTALL.md) on `PATH`. Both commands already contain the quoted handle and
the same absolute `--canonfs-root` used by Python. `verify` checks the stored
object. `get` sends its original bytes directly to stdout. Use the printed
`get` command as-is for raw bytes. This path requires neither a staging file nor
`put-file`.

## 3. Change the approval threshold and compare

Copy the command after `Rerun:`. It preserves the inputs and raises the approval
threshold to `80`, so score `75` now returns `0` (`review`). It carries the original
digest in `--compare-to`. Copy the new `Read:` and `Compare:` commands to recover
the revised result and verify both records by digest in fresh processes. The
comparison should report `same_digest: false` and `same_bytes: false`.

## 4. Add a rule and choose its precedence

Open the downloaded `canonfs_decision_workflow.py` and find `fn decide` inside
`build_decision_program`. The rules are evaluated from top to bottom. The first
matching rule returns immediately. A nonzero risk flag comes first and forces
`-1` (`deny`). Approval precedes review, so a score at or above both thresholds
is approved when the risk flag is zero.

To force a manual review for score `75`, add this block after the risk check and
before the approval check. Keep the doubled braces because the T81Lang source
is inside a Python f-string.

```text
    if (score == 75) {{
        return 0;
    }}
```

Run the command in step 2 again. Score `75` now qualifies for both the new rule
and approval at threshold `70`. The new rule wins because it comes first. If
placed after the approval check, approval wins. Use the new `Read:` command to
verify the stored result. The digest identifies the result bytes, so a rule
change that leaves the payload identical can produce the same digest.

## Error semantics

`CanonRef.from_hex()` requires 64 ASCII hex characters without whitespace or
prefixes. `CanonRef.from_bytes()` requires 32 bytes. Invalid lengths or content
raise `ValueError`, and incorrect types raise `TypeError`. A valid digest missing
from the store raises `RuntimeError` with `NotFound`.

## 5. Drive the MCP server with `McpClient`

Create a workspace with a starter Axion policy:

```bash
t81_bin=$(python -c "import t81; print(t81.cli_path())")
mkdir -p workspace
"$t81_bin" mcp init --root workspace
```

Then inspect the server and dry-run the policy from Python:

```python
import t81

with t81.McpClient("workspace") as client:
    print(len(client.list_tools()))  # 17
    boot = client.session_bootstrap("workspace")
    print(boot["axion_policy_present"])
    pre = client.policy_preflight("axion_root.apl", ["src/app.py", "config/prod.json"])
    for result in pre["results"]:
        print(result["path"], result["verdict"])
```

With the starter policy, `src/app.py` is `Allow` and `config/prod.json` is
`Defer`. `McpClient` also wraps `tx_begin`, `tx_commit`, `tx_abort`,
`policy_validate`, and `receipt_inspect`. Use `client.call(name, arguments)` for
any other tool. Pass `ternaryos_policy="ternaryos.apl"` to start the opt-in
TernaryOS tools. See the [Agent Sidecar Quickstart](AGENT_SIDECAR_QUICKSTART.md)
for a full transaction.

## 6. Other SDK modules

| Module | Purpose |
| :--- | :--- |
| `t81.advisory` | `AdvisoryProposer` routes advisory proposals through the deterministic control plane |
| `t81.eval_compare` | Cost-to-outcome comparison with `compare_providers` and `DifficultyRouter` |
| `t81.inspector` | Offline receipt and ledger inspection (`t81-inspect`) |
| `t81.base81_resolver` | Draft RFC-00D0 Base-81 service descriptor seed |
| `t81.crypto_agility` | Draft RFC-00D4-PQC signature envelopes and crypto-epoch policy |
| `t81.federated_handoff` | Offline-verifiable federated handoff bundles |
| `t81.tisc_codegen` | Experimental TISC graph compiler |
| `t81.examples.stranger_proof` | End-to-end proof (`t81-stranger-proof`) |
