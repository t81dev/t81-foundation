"""Tests for the pure-Python `t81.McpClient` and top-level SDK exports."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "sdk" / "python"))

import t81  # noqa: E402


class TestMcpClientAndExports(unittest.TestCase):
    def test_top_level_exports_without_native_ext(self) -> None:
        self.assertIsInstance(t81.__version__, str)
        self.assertTrue(len(t81.__version__) > 0)
        for name in (
            "cli_path",
            "McpClient",
            "McpRpcError",
            "eval_compare",
            "CostOutcomeRecord",
            "DifficultyRouter",
            "compare_providers",
        ):
            self.assertIn(name, t81.__all__)
            self.assertTrue(hasattr(t81, name))

    def test_mcp_init_and_end_to_end_airlock_via_client(self) -> None:
        t81_bin = os.environ.get("T81_BIN")
        if t81_bin:
            bin_path = Path(t81_bin)
        else:
            bin_path = t81.cli_path()

        with tempfile.TemporaryDirectory(prefix="t81_mcp_client_test_") as tmp:
            ws = Path(tmp)
            init_res = subprocess.run(
                [str(bin_path), "mcp", "init", "--root", str(ws), "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            init_json = json.loads(init_res.stdout)
            self.assertEqual(init_json["schema"], "t81.mcp-init.v1")
            self.assertTrue(init_json["ok"])
            self.assertTrue(init_json["policy_created"])
            policy_path = Path(init_json["policy_path"])
            self.assertTrue(policy_path.is_file())
            kit_policy = (REPO_ROOT / "examples" / "agent-airlock-kit" / "axion_root.apl").read_text(
                encoding="utf-8"
            )
            self.assertEqual(policy_path.read_text(encoding="utf-8"), kit_policy)

            hook_push = subprocess.run(
                [
                    str(bin_path),
                    "hook",
                    "eval",
                    "--policy",
                    str(policy_path),
                    "--root",
                    str(ws),
                    "--json",
                ],
                input='{"tool_input":{"command":"git push origin main"}}\n',
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(hook_push.returncode, 0)
            push_json = json.loads(hook_push.stdout)
            self.assertEqual(push_json["trit"], 0)
            self.assertEqual(push_json["verdict"], "Defer")
            self.assertEqual(push_json["matched_rule"], "defer-cmd:git push*")

            hook_rm = subprocess.run(
                [
                    str(bin_path),
                    "hook",
                    "eval",
                    "--policy",
                    str(policy_path),
                    "--root",
                    str(ws),
                    "--json",
                ],
                input='{"tool_input":{"command":"rm -rf /"}}\n',
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(hook_rm.returncode, 0)
            rm_json = json.loads(hook_rm.stdout)
            self.assertEqual(rm_json["trit"], -1)
            self.assertEqual(rm_json["verdict"], "Deny")
            self.assertEqual(rm_json["matched_rule"], "deny-cmd:rm -rf *")

            (ws / "config").mkdir()
            target = ws / "config" / "prod.json"
            target.write_text('{"limit":10}\n', encoding="utf-8")

            with t81.McpClient(ws, binary=bin_path) as client:
                tools = client.list_tools()
                self.assertEqual(len(tools), 17)
                tool_names = {t["name"] for t in tools}
                self.assertIn("t81.receipt_inspect", tool_names)
                self.assertIn("t81.policy_preflight", tool_names)

                # Dry-run preflight with zero side effects
                (ws / "src").mkdir()
                (ws / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
                pf = client.policy_preflight(
                    policy_path,
                    [ws / "src" / "app.py", target, policy_path, "/etc/passwd"],
                )
                self.assertTrue(pf["ok"])
                self.assertTrue(pf["dry_run"])
                self.assertEqual(pf["summary"]["allow_count"], 1)
                self.assertEqual(pf["summary"]["defer_count"], 1)
                self.assertEqual(pf["summary"]["deny_count"], 2)
                by_rel = {r["path"]: r for r in pf["results"]}
                self.assertEqual(by_rel[str(ws / "src" / "app.py")]["trit"], 1)
                self.assertEqual(by_rel[str(target)]["trit"], 0)
                self.assertTrue(by_rel[str(target)]["decision_reason"]["flippable"])
                self.assertIn(
                    "allow-path:config/prod.json",
                    by_rel[str(target)]["decision_reason"]["minimal_delta"]["suggested_clause"],
                )
                self.assertFalse(by_rel[str(policy_path)]["decision_reason"]["flippable"])
                self.assertFalse(by_rel["/etc/passwd"]["decision_reason"]["flippable"])
                # Preflight must leave no ledger behind
                self.assertFalse((ws / ".t81_receipt_ledger").exists())

                val = client.policy_validate(policy_path)
                self.assertTrue(val["ok"])
                self.assertTrue(val["valid"])

                tx = client.tx_begin(
                    target_path=target,
                    backup_dir=ws / ".bk",
                    agent_id="sdk-test",
                    isolated=True,
                )
                self.assertTrue(tx["ok"])
                Path(tx["staging_path"]).write_text('{"limit":42}\n', encoding="utf-8")

                commit = client.tx_commit(
                    tx_id=tx["tx_id"],
                    policy_path=policy_path,
                    agent_id="sdk-test",
                    justification="Raise connection limit from 10 to 42 for burst load",
                    alternatives=["Move limit override into src/defaults.py (allow-path:src/**)"],
                )
                self.assertEqual(commit["verdict"], "Defer")
                self.assertEqual(commit["trit"], 0)
                self.assertTrue(commit.get("quarantine_canonfs_ref"))
                self.assertTrue(commit.get("receipt_canonfs_ref"))
                self.assertEqual(commit["receipt_canonfs_ref"], commit["evidence_canonfs_ref"])
                self.assertTrue(commit["decision_reason"]["flippable"])
                self.assertIn(
                    "allow-path:config/prod.json",
                    commit["decision_reason"]["minimal_delta"]["suggested_clause"],
                )

                boot = client.session_bootstrap(ws)
                self.assertTrue(boot["axion_policy_present"])
                self.assertTrue(boot["receipt_ledger_present"])
                self.assertEqual(boot["pending_quarantines"], 1)

                insp = client.receipt_inspect(agent_id="sdk-test", trit=0, status="pending", limit=5)
                self.assertTrue(insp["ok"])
                self.assertEqual(insp["summary"]["total_receipts"], 1)
                self.assertEqual(insp["summary"]["verified_signatures"], 1)
                self.assertEqual(insp["summary"]["pending_quarantines"], 1)
                q_advisory = insp["quarantines"][0]["agent_advisory"]
                self.assertEqual(q_advisory["author_plane"], "agent_advisory")
                self.assertIn("burst load", q_advisory["justification"])
                self.assertEqual(len(q_advisory["alternatives"]), 1)

                # Filter mismatch returns 0 matching receipts while preserving ledger integrity
                insp_other = client.receipt_inspect(agent_id="other-agent")
                self.assertTrue(insp_other["ok"])
                self.assertEqual(insp_other["summary"]["total_receipts"], 0)

            # Export forensic bundle directly using receipt_canonfs_ref from tx_commit
            bundle = ws / "bundle"
            exp = subprocess.run(
                [
                    str(bin_path),
                    "receipt",
                    "export",
                    "--receipt",
                    commit["receipt_canonfs_ref"],
                    "--out",
                    str(bundle),
                    "--ledger",
                    str(ws / ".t81_receipt_ledger"),
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertTrue(json.loads(exp.stdout)["ok"])
            verify = subprocess.run(
                [str(bin_path), "receipt", "inspect", "--bundle", str(bundle), "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            vjson = json.loads(verify.stdout)
            self.assertTrue(vjson["ok"])
            self.assertEqual(vjson["summary"]["verified_signatures"], 1)

            # 1. t81 receipt diff --quarantine (JSON + text)
            diff_res = subprocess.run(
                [
                    str(bin_path),
                    "receipt",
                    "diff",
                    "--quarantine",
                    commit["quarantine_canonfs_ref"],
                    "--root",
                    str(ws),
                    "--ledger",
                    str(ws / ".t81_receipt_ledger"),
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            djson = json.loads(diff_res.stdout)
            self.assertEqual(djson["schema"], "t81.receipt-diff.v1")
            self.assertTrue(djson["ok"])
            self.assertIn("burst load", djson["agent_advisory"]["justification"])
            diff_lines = djson["files"][0]["diff_lines"]
            self.assertIn('-{"limit":10}', diff_lines)
            self.assertIn('+{"limit":42}', diff_lines)

            # 2. Action-intent command gating + t81 hook eval + expected_read_hashes
            cmd_policy = ws / "cmd_policy.apl"
            cmd_policy.write_text(
                "(policy\n"
                "  (tier 1)\n"
                '  (require-axion-event (reason "allow-path:src/**"))\n'
                '  (require-axion-event (reason "defer-path:config/**"))\n'
                '  (require-axion-event (reason "allow-cmd:pytest *"))\n'
                '  (require-axion-event (reason "defer-cmd:git push *"))\n'
                '  (require-axion-event (reason "deny-cmd:rm -rf *")))\n',
                encoding="utf-8",
            )

            def eval_hook(payload: dict) -> tuple[int, dict]:
                r = subprocess.run(
                    [
                        str(bin_path),
                        "hook",
                        "eval",
                        "--policy",
                        str(cmd_policy),
                        "--root",
                        str(ws),
                        "--json",
                    ],
                    input=json.dumps(payload),
                    capture_output=True,
                    text=True,
                )
                return r.returncode, json.loads(r.stdout)

            rc_ok, h_ok = eval_hook({"tool_input": {"file_path": str(ws / "src" / "app.py")}})
            self.assertEqual(rc_ok, 0)
            self.assertEqual(h_ok["decision"], "allow")
            rc_def, h_def = eval_hook({"tool_input": {"file_path": str(target)}})
            self.assertEqual(rc_def, 2)
            self.assertEqual(h_def["trit"], 0)
            self.assertEqual(h_def["decision"], "ask")
            rc_imm, h_imm = eval_hook({"tool_input": {"file_path": str(policy_path)}})
            self.assertEqual(rc_imm, 2)
            self.assertFalse(h_imm["decision_reason"]["flippable"])

            rc_c1, h_c1 = eval_hook({"tool_input": {"command": "pytest tests/"}})
            self.assertEqual(rc_c1, 0)
            self.assertEqual(h_c1["trit"], 1)
            rc_c2, h_c2 = eval_hook({"tool_input": {"command": "git push origin main"}})
            self.assertEqual(rc_c2, 2)
            self.assertEqual(h_c2["trit"], 0)
            self.assertEqual(h_c2["decision"], "ask")
            rc_c3, h_c3 = eval_hook({"tool_input": {"command": "rm -rf /tmp/foo"}})
            self.assertEqual(rc_c3, 2)
            self.assertEqual(h_c3["trit"], -1)
            self.assertEqual(h_c3["decision"], "deny")

            # 3. Preflight commands + expected_read_hashes stale dependency check
            dep_file = ws / "src" / "schema.h"
            dep_file.write_text("#define VER 1\n", encoding="utf-8")
            with t81.McpClient(ws, binary=bin_path) as client:
                pf_cmd = client.policy_preflight(
                    cmd_policy,
                    commands=["pytest -q", "git push origin main", "rm -rf /"],
                )
                self.assertTrue(pf_cmd["ok"])
                self.assertEqual(pf_cmd["summary"]["allow_count"], 1)
                self.assertEqual(pf_cmd["summary"]["defer_count"], 1)
                self.assertEqual(pf_cmd["summary"]["deny_count"], 1)

                dep_hash = client.call("t81.determinism_hash", {"path": str(dep_file)})["sha3_512"]
                tx2 = client.tx_begin(
                    target_path=ws / "src" / "app.py",
                    backup_dir=ws / ".bk2",
                    agent_id="sdk-test",
                    isolated=True,
                )
                Path(tx2["staging_path"]).write_text("x = 2\n", encoding="utf-8")
                # Mutate read-set dependency before commit -> must fail closed!
                dep_file.write_text("#define VER 2\n", encoding="utf-8")
                stale = client.tx_commit(
                    tx_id=tx2["tx_id"],
                    policy_path=cmd_policy,
                    agent_id="sdk-test",
                    expected_read_hashes={str(dep_file): dep_hash},
                )
                self.assertFalse(stale["ok"])
                self.assertEqual(stale["trit"], -1)
                self.assertEqual(stale["code"], "ERR_STALE_READ_SET")


if __name__ == "__main__":
    unittest.main()
