# Agent Surface: MCP Tools vs SDK-Only

**Status:** Active guidance (non-normative)  
**Last Updated:** 2026-12-11

## Purpose

Tell an agent (or human wiring an agent) what belongs on the native MCP control plane versus what stays a local Python import. This preserves the v4.0.0 substrate / ecosystem boundary and `DEC-004`.

## Native MCP (17 tools — `t81 mcp serve`)

Governance, transactions, Dual-Rail checkpoint tools, and read-only inspection. These are the only surfaces that may admit artifacts, mutate under policy, or seal receipts.

| Tool | Role |
| :--- | :--- |
| `t81.policy_validate` / `t81.policy_test` / `t81.get_effective_policy` / `t81.gate_check` / `t81.policy_preflight` | Policy admission and dry-run |
| `t81.canonfs_fsck` / `t81.determinism_hash` / `t81.session_bootstrap` | Integrity and workspace ground truth |
| `t81.tx_begin` / `t81.tx_commit` / `t81.tx_abort` | Isolated mutate → fail-closed commit |
| `t81.verify_subgraph` / `t81.run_subgraph` | Narrowed TISC under Axion |
| `t81.diff_check` / `t81.memory_search` / `t81.adapter_apply` | Dual-Rail checkpoints and saturated adapters |
| `t81.receipt_inspect` | Read-only receipt / quarantine inspection |

Do not add discrete-math or Plane 2 neural helpers to this list without an RFC amendment.

## SDK-only (import `t81`, not `tools/call`)

| Module | Role |
| :--- | :--- |
| `t81.discrete` / `t81.discrete_*` | Finite discrete-math reference |
| `t81.discrete_process` | Pure Dual-Rail integer accumulator / 128-trit block skip oracle |
| `t81.plane2` | Non-promoting Horizon D advisory scaffold (`commit_authority: false`) |
| `t81.AdvisoryProposer` | Plane 2 → MCP bridge for file edits under policy |
| `t81.eval_compare` / `t81.base81_resolver` / `t81.crypto_agility` | Evaluation and contract helpers |

`rail_dot` results must not be written into `tx_commit.max_abs_err`. That field is a VM-path gate.

## Golden consumer loop

`examples/external-consumer-template/agent_golden_loop.py` exercises preflight deny → isolated commit → receipt inspect, plus a Plane 2 security-monitor tighten-only check with `promoted: false`.
