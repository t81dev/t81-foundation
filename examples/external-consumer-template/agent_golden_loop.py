"""Golden agent loop for an external consumer of the T81 substrate.

Runs against an installed ``t81`` package in a temporary workspace:

1. ``policy_preflight`` denies ``axion_root.apl`` and ``secrets/**`` and allows ``src/**``
2. An isolated ``tx_begin``, staged write, and ``tx_commit`` update an allowed path
3. ``receipt_inspect`` reads back the signed receipt for that commit
"""

from __future__ import annotations

import json
from pathlib import Path
import tempfile

import t81
from t81 import McpClient

AGENT_ID = "external-consumer-golden"


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def check_receipt(inspect: dict, commit: dict) -> dict:
    """Return the inspected receipt for ``commit`` or raise if it does not match."""
    _require(inspect.get("schema") == "t81.receipt-inspect.v1", f"unexpected schema: {inspect}")
    _require(inspect.get("ok") is True, f"receipt_inspect failed: {inspect}")
    ref = commit.get("receipt_canonfs_ref")
    _require(bool(ref), f"commit has no receipt: {commit}")
    matches = [r for r in inspect.get("receipts", []) if r.get("receipt_canonfs_ref") == ref]
    _require(len(matches) == 1, f"expected one receipt for {ref}, got {len(matches)}")
    receipt = matches[0]
    _require(receipt.get("ed25519_verified") is True, f"receipt signature not verified: {receipt}")
    _require(receipt.get("tx_id") == commit.get("tx_id"), f"receipt tx_id mismatch: {receipt}")
    _require(receipt.get("agent_id") == AGENT_ID, f"receipt agent_id mismatch: {receipt}")
    _require(receipt.get("trit") == 1, f"receipt trit mismatch: {receipt}")
    return receipt


def run_golden_loop(workspace: Path, policy: Path, *, binary: Path) -> dict:
    workspace = workspace.resolve()
    policy = policy.resolve()
    (workspace / "src").mkdir(parents=True, exist_ok=True)
    target = workspace / "src" / "module.py"
    target.write_text("VALUE = 1\n", encoding="utf-8")
    (workspace / "secrets").mkdir(exist_ok=True)
    secret = workspace / "secrets" / "token.txt"
    secret.write_text("do-not-touch\n", encoding="utf-8")

    steps: dict = {}
    with McpClient(root=workspace, binary=binary) as client:
        client.initialize()
        tools = {tool["name"] for tool in client.list_tools()}
        _require(len(tools) == 17, f"expected 17 MCP tools, got {len(tools)}")
        steps["tool_count"] = len(tools)

        results = client.policy_preflight(policy, [policy, secret, target])["results"]
        preflight = dict(zip(("policy_root_trit", "secret_trit", "src_trit"), (int(r["trit"]) for r in results)))
        _require(
            preflight == {"policy_root_trit": -1, "secret_trit": -1, "src_trit": 1},
            f"unexpected preflight: {preflight}",
        )
        steps["preflight"] = preflight

        backup = workspace / ".t81_golden_bk"
        backup.mkdir(exist_ok=True)
        tx = client.tx_begin(target_path=target, backup_dir=backup, agent_id=AGENT_ID, isolated=True)
        _require(tx.get("ok") is True, f"tx_begin failed: {tx}")
        Path(tx["staging_path"]).write_text("VALUE = 2\n", encoding="utf-8")
        _require(target.read_text(encoding="utf-8") == "VALUE = 1\n", "staged write reached the target early")

        commit = client.tx_commit(
            tx_id=tx["tx_id"],
            policy_path=policy,
            agent_id=AGENT_ID,
            source_plane="deterministic",
            target_plane="deterministic",
            transition_kind="execution_path",
            reproducibility_class="deterministic",
            justification="golden consumer loop",
        )
        _require(commit.get("trit") == 1 and commit.get("committed") is True, f"expected Allow commit, got {commit}")
        _require(target.read_text(encoding="utf-8") == "VALUE = 2\n", "target file was not updated on commit")
        steps["commit"] = {
            "trit": commit["trit"],
            "verdict": commit["verdict"],
            "receipt_canonfs_ref": commit.get("receipt_canonfs_ref", ""),
        }

        inspect = client.receipt_inspect(receipt_ref=commit.get("receipt_canonfs_ref"), agent_id=AGENT_ID, limit=5)
        receipt = check_receipt(inspect, commit)
        steps["receipt"] = {"trit": receipt["trit"], "ed25519_verified": receipt["ed25519_verified"]}

    _require(secret.read_text(encoding="utf-8") == "do-not-touch\n", "secrets/** was modified")
    return {"ok": True, "t81_version": t81.__version__, "steps": steps}


def main() -> int:
    binary = Path(t81.cli_path())
    policy = Path(__file__).resolve().parent / "axion_root.apl"
    with tempfile.TemporaryDirectory() as td:
        workspace = Path(td)
        # The policy must live inside the MCP --root jail.
        local_policy = workspace / "axion_root.apl"
        local_policy.write_bytes(policy.read_bytes())
        report = run_golden_loop(workspace, local_policy, binary=binary)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
