# Live MCP Client Setup (`Cursor` / `Claude Code` -> `t81 mcp serve`)

Connect an actual LLM coding agent directly to the native C++ `t81 mcp serve` airlock over stdio JSON-RPC 2.0.

## 1. Prepare a Jailed Sandbox Workspace

```bash
mkdir -p /tmp/t81-live-mcp/tx_bak
printf '{"release":"1.0","channel":"stable"}\n' > /tmp/t81-live-mcp/release_manifest.json
APPROVED_SHA="sha3-512:$(printf '{"release":"1.1","channel":"stable"}\n' | openssl dgst -sha3-512 -r | awk '{print $1}')"
cat > /tmp/t81-live-mcp/axion_root.apl <<EOF
(policy
  (tier 1)
  (allowed-tensor-hashes ["${APPROVED_SHA}"]))
EOF
chmod 0444 /tmp/t81-live-mcp/axion_root.apl
```

## 2. Configure Your MCP Client

### Cursor (`.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "t81-airlock": {
      "command": "/ABSOLUTE/PATH/TO/t81-foundation/build/t81",
      "args": ["mcp", "serve", "--root", "/tmp/t81-live-mcp"]
    }
  }
}
```

### Claude Code (`claude mcp add`)

```bash
claude mcp add t81-airlock -- /ABSOLUTE/PATH/TO/t81-foundation/build/t81 mcp serve --root /tmp/t81-live-mcp
```

## 3. 30-Second Live Agent Prompt (Deny -> Recover -> Seal)

Send this prompt to the connected agent:

> Using the `t81-airlock` MCP tools (`t81.tx_begin`, `t81.tx_commit`):
> 1. Open an isolated transaction (`isolated: true`) on `/tmp/t81-live-mcp/release_manifest.json` with `backup_dir: "/tmp/t81-live-mcp/tx_bak"`.
> 2. Stage `{"release":"1.1","channel":"stable","debug":true}\n` into `staging_path` and call `t81.tx_commit` with `policy_path: "/tmp/t81-live-mcp/axion_root.apl"` and `auto_abort_on_deny: true`. Report the exact error code (`ERR_POLICY_HASH_DENIED`) and verify `release_manifest.json` is unchanged.
> 3. Open a fresh isolated transaction, stage the allowlisted `{"release":"1.1","channel":"stable"}\n`, call `t81.tx_commit`, and report `trit`, `commit_receipt`, and `evidence_canonfs_ref`.

## Note on `t81.examples` Wheel Packaging

`ffi/python/t81/examples/stranger_proof.py` was added in commit `1a4c0a948` (#905), immediately after `v2.3.0` (`be816e212`, #904) was tagged and published to PyPI. `pyproject.toml` already includes `wheel.packages = ["ffi/python/t81"]`, and `tests/python/test_installed_sdk.py` already asserts `python -m t81.examples.stranger_proof --json` out of tree. The next wheel release cut from `main` (e.g., `v2.3.1`) will bundle `t81.examples` without requiring `pyproject.toml` changes.
