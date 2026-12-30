# T81 Agent Airlock Kit (Drop-In External Repo Starter)

Drop-in configuration kit for running coding agents (Claude Code, Cursor, Codex, or CI bots) behind T81's fail-closed `Axion` policy engine, `t81 hook eval` PreToolUse bridge, 17-tool native C++ MCP server, and offline Ed25519 `RFC-00D4` receipt bundles.

## 60-Second Setup

1. **Verify your `t81` install:**
   ```bash
   t81 env doctor --smoke
   ```

2. **Copy the starter policy into your repository root:**
   ```bash
   cp examples/agent-airlock-kit/axion_root.apl ./axion_root.apl
   ```
   Customize `allow-path:`, `defer-path:`, `deny-path:`, `allow-cmd:`, and `deny-cmd:` rules for your repo.

3. **Wire the PreToolUse hook (Claude Code):**
   Copy `claude-code-settings.json` into `.claude/settings.json` (or merge its `hooks.PreToolUse` block). Every `Edit`, `Write`, or `Bash` tool call is evaluated by `t81 hook eval --policy axion_root.apl --root . --json` before execution (exit `0` = Allow, exit `2` = Defer/Deny, fail-closed on shell command chaining and `axion_root.apl` edits).

4. **Wire the native MCP server (Claude Code / Cursor / generic MCP clients):**
   Copy `mcp.json` into your MCP client configuration (`.mcp.json` or `.cursor/mcp.json`) to expose all 17 native C++ tools confined to `--root .`.

5. **Verify exported receipt bundles on PRs (GitHub Actions):**
   Copy `verify-t81-receipts.yml` into `.github/workflows/verify-t81-receipts.yml` to verify any exported `RFC-00D4` forensic receipt bundles under `.t81/bundles/` on pull requests.

## Day-to-Day Operator Commands

```bash
# Inspect all receipts, quarantines, and RFC-00D9 grants in the ledger
t81 receipt inspect --ledger .t81_receipt_ledger --json

# Review and approve a trit=0 deferred quarantine
t81 receipt diff --quarantine <64-hex> --root . --ledger .t81_receipt_ledger
t81 receipt approve --quarantine <64-hex> --root . --ledger .t81_receipt_ledger \
  --approver human-op --require-distinct-approver --json

# Grant time- and use-bounded subtree elevation (RFC-00D9) without editing axion_root.apl
t81 receipt grant-elevation --agent-id coding-agent --approver human-op \
  --scope-glob "config/staging/**" --policy axion_root.apl \
  --max-uses 3 --expires-utc 2027-01-01T00:00:00Z --require-distinct-approver --json

# Verify offline RFC-00D0 + RFC-00D4-PQC federated handoffs & signature envelopes against axion_root.apl
t81 receipt verify-handoff --bundle .t81/handoffs/handoff.json --keys .t81/keys.json --policy axion_root.apl --json
t81 receipt verify-envelope --envelope .t81/envelopes/sig.json --payload .t81/envelopes/sig.payload --keys .t81/keys.json --policy axion_root.apl --json
```
