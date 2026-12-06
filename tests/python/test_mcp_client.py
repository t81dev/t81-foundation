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
sys.path.insert(0, str(REPO_ROOT / "ffi" / "python"))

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

            (ws / "config").mkdir()
            target = ws / "config" / "prod.json"
            target.write_text('{"limit":10}\n', encoding="utf-8")

            with t81.McpClient(ws, binary=bin_path) as client:
                tools = client.list_tools()
                self.assertEqual(len(tools), 16)
                self.assertTrue(any(t["name"] == "t81.receipt_inspect" for t in tools))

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
                )
                self.assertEqual(commit["verdict"], "Defer")
                self.assertEqual(commit["trit"], 0)
                self.assertTrue(commit.get("quarantine_canonfs_ref"))
                self.assertTrue(commit.get("receipt_canonfs_ref"))
                self.assertEqual(commit["receipt_canonfs_ref"], commit["evidence_canonfs_ref"])

                boot = client.session_bootstrap(ws)
                self.assertTrue(boot["axion_policy_present"])
                self.assertTrue(boot["receipt_ledger_present"])
                self.assertEqual(boot["pending_quarantines"], 1)

                insp = client.receipt_inspect()
                self.assertTrue(insp["ok"])
                self.assertEqual(insp["summary"]["total_receipts"], 1)
                self.assertEqual(insp["summary"]["verified_signatures"], 1)
                self.assertEqual(insp["summary"]["pending_quarantines"], 1)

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


if __name__ == "__main__":
    unittest.main()
