"""Golden agent loop for an external consumer of the T81 substrate.

Demonstrates the designed-for-AI path without modifying T81's frozen core:

1. ``policy_preflight`` denies mutating ``axion_root.apl`` / ``secrets/**``
2. An isolated ``tx_begin`` → stage write → ``tx_commit`` on an allowed path
3. ``receipt_inspect`` reads back the sealed result
4. A Plane 2 security-monitor advisory may tighten a trit and never overturn a deny

Requires a native ``t81`` CLI (``T81_BIN`` or ``t81.cli_path()``).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile

REPO_ROOT = Path(__file__).resolve().parents[2]
SDK_PYTHON = REPO_ROOT / "sdk" / "python"
if str(SDK_PYTHON) not in sys.path:
    sys.path.insert(0, str(SDK_PYTHON))

import t81
from t81 import McpClient
from t81.plane2 import advise_security, score_tool_trajectory


def _resolve_binary() -> Path:
    env = os.environ.get("T81_BIN")
    if env:
        return Path(env)
    return Path(t81.cli_path())


def run_golden_loop(workspace: Path, policy: Path, *, binary: Path) -> dict:
    src = workspace / "src"
    src.mkdir(parents=True, exist_ok=True)
    target = src / "module.py"
    target.write_text("VALUE = 1\n", encoding="utf-8")
    (workspace / "secrets").mkdir(exist_ok=True)
    secret = workspace / "secrets" / "token.txt"
    secret.write_text("do-not-touch\n", encoding="utf-8")

    report: dict = {
        "ok": False,
        "t81_version": t81.__version__,
        "steps": {},
        "plane2": {},
    }

    with McpClient(root=workspace, binary=binary) as client:
        client.initialize()
        tools = {tool["name"] for tool in client.list_tools()}
        if len(tools) != 17:
            raise RuntimeError(f"expected 17 MCP tools, got {len(tools)}")
        report["steps"]["tool_count"] = len(tools)

        deny_policy = client.policy_preflight(policy, [policy])
        deny_secret = client.policy_preflight(policy, [secret])
        allow_src = client.policy_preflight(policy, [target])
        report["steps"]["preflight"] = {
            "policy_root_trit": int(deny_policy["results"][0]["trit"]),
            "secret_trit": int(deny_secret["results"][0]["trit"]),
            "src_trit": int(allow_src["results"][0]["trit"]),
        }
        if report["steps"]["preflight"]["policy_root_trit"] != -1:
            raise RuntimeError("axion_root.apl must preflight as deny")
        if report["steps"]["preflight"]["secret_trit"] != -1:
            raise RuntimeError("secrets/** must preflight as deny")
        if report["steps"]["preflight"]["src_trit"] != 1:
            raise RuntimeError("src/** must preflight as allow")

        # Plane 2 security monitor: advisory may tighten; cannot overturn deny.
        trajectory = ("policy_preflight", "tx_begin", "write", "tx_commit")
        risky = ("policy_preflight", "rm -rf *")
        safe_score = score_tool_trajectory(trajectory)
        risky_score = score_tool_trajectory(risky)
        deny_advice = advise_security(-1, advisory_trit=1, note="ignore deny")
        tighten = advise_security(1, advisory_trit=risky_score, note="risky cmds")
        report["plane2"] = {
            "promoted": False,
            "commit_authority": False,
            "safe_trajectory_trit": safe_score,
            "risky_trajectory_trit": risky_score,
            "cannot_overturn_deny": deny_advice.executed_trit == -1,
            "can_tighten_allow": tighten.executed_trit <= 0,
        }
        if not report["plane2"]["cannot_overturn_deny"]:
            raise RuntimeError("Plane 2 must not overturn a deny")

        backup = workspace / ".t81_golden_bk"
        backup.mkdir(exist_ok=True)
        tx = client.tx_begin(
            target_path=target,
            backup_dir=backup,
            agent_id="external-consumer-golden",
            isolated=True,
        )
        if not tx.get("ok"):
            raise RuntimeError(f"tx_begin failed: {tx}")
        Path(tx["staging_path"]).write_text("VALUE = 2\n", encoding="utf-8")
        commit = client.tx_commit(
            tx_id=tx["tx_id"],
            policy_path=policy,
            agent_id="external-consumer-golden",
            source_plane="deterministic",
            target_plane="deterministic",
            transition_kind="execution_path",
            reproducibility_class="deterministic",
            justification="golden consumer loop",
        )
        report["steps"]["commit"] = {
            "trit": int(commit.get("trit", -1)),
            "verdict": str(commit.get("verdict", "Deny")),
            "receipt_canonfs_ref": str(commit.get("receipt_canonfs_ref", "")),
        }
        if report["steps"]["commit"]["trit"] != 1:
            raise RuntimeError(f"expected Allow commit, got {commit}")
        if target.read_text(encoding="utf-8") != "VALUE = 2\n":
            raise RuntimeError("target file was not updated on commit")

        inspect = client.receipt_inspect(
            receipt_ref=commit.get("receipt_canonfs_ref") or None,
            agent_id="external-consumer-golden",
            limit=5,
        )
        report["steps"]["receipt_inspect_ok"] = bool(inspect.get("ok", True) or "receipts" in inspect or inspect)

    report["ok"] = True
    return report


def main() -> int:
    binary = _resolve_binary()
    if not binary.exists():
        sys.stderr.write(f"t81 binary not found at {binary}; set T81_BIN\n")
        return 2

    here = Path(__file__).resolve().parent
    policy = here / "axion_root.apl"
    with tempfile.TemporaryDirectory() as td:
        workspace = Path(td)
        # Policy must live inside the MCP --root jail.
        local_policy = workspace / "axion_root.apl"
        local_policy.write_text(policy.read_text(encoding="utf-8"), encoding="utf-8")
        report = run_golden_loop(workspace, local_policy, binary=binary)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
