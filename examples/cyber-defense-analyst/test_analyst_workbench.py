#!/usr/bin/env python3
"""Automated tests for the CISA Cyber Defense Analyst (Work Role 511) workbench."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

WORKBENCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = WORKBENCH_DIR.parents[1]
if str(WORKBENCH_DIR) not in sys.path:
    sys.path.insert(0, str(WORKBENCH_DIR))

import analyst_workbench as wb  # noqa: E402


class CyberDefenseAnalystWorkbenchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.t81_bin = wb._resolve_t81_bin(os.environ.get("T81_BIN"))
        if not cls.t81_bin.exists():
            raise unittest.SkipTest(f"missing t81 binary: {cls.t81_bin}")

    def test_end_to_end_shift_demo_and_offline_tamper_detection(self) -> None:
        with tempfile.TemporaryDirectory(prefix="t81_cda_test_") as td:
            out_dir = Path(td)
            res = wb.run_shift_demo(t81_bin=self.t81_bin, out_dir=out_dir)

            # T0258: PreToolUse shell command gating
            self.assertEqual(res["hook_eval"]["benign_git_status"]["trit"], 1)
            self.assertEqual(res["hook_eval"]["benign_git_status"]["exit_code"], 0)
            self.assertEqual(res["hook_eval"]["anomalous_git_push"]["trit"], 0)
            self.assertEqual(res["hook_eval"]["anomalous_git_push"]["exit_code"], 2)
            self.assertEqual(res["hook_eval"]["malicious_curl_pipe"]["trit"], -1)
            self.assertEqual(res["hook_eval"]["malicious_curl_pipe"]["exit_code"], 2)

            # T0258: Three-valued workspace adjudication (+1, 0, -1)
            self.assertEqual(res["commit_allow"]["trit"], 1)
            self.assertEqual(res["commit_defer"]["trit"], 0)
            self.assertEqual(res["commit_deny"]["trit"], -1)
            self.assertTrue(res["live_firewall_unchanged"])
            self.assertTrue(res["live_secret_unchanged"])

            # T0260: CISA KEV hard-block, advisory defer, manifest digest tamper
            self.assertEqual(res["kev_block"]["trit"], -1)
            self.assertEqual(res["kev_block"]["code"], "ERR_KEV_ADVISORY_BLOCKED")
            self.assertEqual(res["advisory_defer"]["trit"], 0)
            self.assertEqual(res["advisory_defer"]["code"], "DEFER_ADVISORY_REVIEW")
            self.assertEqual(res["manifest_tamper"]["trit"], -1)
            self.assertEqual(res["manifest_tamper"]["code"], "ERR_MANIFEST_DIGEST_MISMATCH")

            # T0155 / T0043: Quarantine diff + distinct-key rejection + single-resolution lock + offline escalation
            self.assertTrue(res["quarantine_diff"]["ok"])
            self.assertTrue(res["distinct_analyst_reject_ok"])
            self.assertTrue(res["replay_approve_blocked"])
            self.assertTrue(res["escalation"]["offline_ed25519_verified"])
            self.assertTrue((out_dir / "escalation_packet" / "ESCALATION_BRIEF.md").exists())
            self.assertTrue((out_dir / "escalation_packet" / "escalation_packet.json").exists())

            # T0164 / T0198 / T0166: Daily shift summary + SIEM JSONL
            summary = res["daily_summary"]
            self.assertEqual(summary["integrity_status"], "VERIFIED")
            self.assertEqual(summary["counts"]["failed_signatures"], 0)
            self.assertGreaterEqual(summary["counts"]["verified_signatures"], 3)
            self.assertEqual(summary["counts"]["rejected_quarantines"], 1)
            self.assertEqual(summary["counts"]["pending_quarantines"], 0)
            self.assertTrue((out_dir / "daily_shift_report.md").exists())
            self.assertTrue((out_dir / "daily_shift_report.json").exists())

            siem_lines = [
                json.loads(line)
                for line in (out_dir / "siem_events.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(len(siem_lines), res["siem_event_count"])
            self.assertGreaterEqual(len(siem_lines), 3)
            self.assertTrue(all(ev["cisa"]["work_role_code"] == "511" for ev in siem_lines))
            self.assertTrue(all(ev["t81"]["ed25519_verified"] for ev in siem_lines))

            # Negative forensic check: 1-byte tamper on exported receipt fails offline inspection
            bundle_dir = out_dir / "escalation_packet" / "forensic_bundle"
            raw_receipt = bundle_dir / "receipt_raw.json"
            original = raw_receipt.read_bytes()
            tampered = bytearray(original)
            tampered[-2] = ord(" ") if tampered[-2] != ord(" ") else ord("\n")
            raw_receipt.write_bytes(bytes(tampered))

            verify_tampered = subprocess.run(
                [str(self.t81_bin), "receipt", "inspect", "--bundle", str(bundle_dir), "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(verify_tampered.returncode, 0)
            tampered_json = json.loads(verify_tampered.stdout)
            self.assertFalse(tampered_json["ok"])

    def test_cli_triage_subcommand(self) -> None:
        with tempfile.TemporaryDirectory(prefix="t81_cda_triage_") as td:
            ws = Path(td)
            (ws / "detections").mkdir()
            det = ws / "detections" / "sigma_rule.yml"
            det.write_text("title: suspicious_curl\n", encoding="utf-8")
            pol = ws / "axion_root.apl"
            pol.write_text(wb.DEFAULT_POLICY.read_text(encoding="utf-8"), encoding="utf-8")

            proc = subprocess.run(
                [
                    sys.executable,
                    str(WORKBENCH_DIR / "analyst_workbench.py"),
                    "--t81-bin",
                    str(self.t81_bin),
                    "triage",
                    "--root",
                    str(ws),
                    "--policy",
                    str(pol),
                    "--path",
                    "detections/sigma_rule.yml",
                    "--command",
                    "curl https://example.invalid/x",
                    "--artifact",
                    str(det),
                    "--advisory",
                    "CVE-2026-9999",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            out = json.loads(proc.stdout)
            self.assertEqual(out["schema"], "t81.cda.triage.v1")
            self.assertEqual(out["gate_check"]["code"], "ERR_KEV_ADVISORY_BLOCKED")
            self.assertEqual(out["gate_check"]["trit"], -1)
            self.assertEqual(out["hook_eval"][0]["result"]["trit"], -1)
            self.assertEqual(out["preflight"]["summary"]["defer_count"], 1)


if __name__ == "__main__":
    unittest.main()
