#!/usr/bin/env python3
"""Automated tests for the FCC Part 11 (EAS / IPAWS) AI-Governance Airlock workbench."""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import tempfile
import unittest

WORKBENCH_DIR = Path(__file__).resolve().parent
if str(WORKBENCH_DIR) not in sys.path:
    sys.path.insert(0, str(WORKBENCH_DIR))

import eas_airlock_workbench as wb  # noqa: E402


class FccEasAirlockWorkbenchTest(unittest.TestCase):
    NOW = datetime(2026, 12, 31, 17, 5, 0, tzinfo=timezone.utc)

    def test_cap12_validation_paths(self) -> None:
        rwt_xml = wb._sample_cap_xml(
            identifier="RWT-001",
            status="Test",
            event="Required Weekly Test",
            same="RWT",
            expires="2026-12-31T18:00:00Z",
        )
        rwt = wb.validate_cap12_xml(rwt_xml, target_lane="logs", now_utc=self.NOW)
        self.assertEqual(rwt["trit"], 1)
        self.assertEqual(rwt["verdict"], "ALLOW")

        # Test alert must NOT enter live broadcast_queue
        rwt_live = wb.validate_cap12_xml(rwt_xml, target_lane="broadcast_queue", now_utc=self.NOW)
        self.assertEqual(rwt_live["trit"], -1)
        self.assertEqual(rwt_live["code"], "ERR_NON_ACTUAL_IN_BROADCAST_QUEUE")

        # Live tornado warning must defer (0) for human operator review
        tor_xml = wb._sample_cap_xml(
            identifier="TOR-042",
            status="Actual",
            event="Tornado Warning",
            same="TOR",
            expires="2026-12-31T18:00:00Z",
        )
        tor = wb.validate_cap12_xml(tor_xml, target_lane="broadcast_queue", now_utc=self.NOW)
        self.assertEqual(tor["trit"], 0)
        self.assertEqual(tor["verdict"], "DEFER")

        # Expired alert fails closed (-1)
        expired_xml = wb._sample_cap_xml(
            identifier="TOR-OLD",
            status="Actual",
            event="Tornado Warning",
            same="TOR",
            expires="2026-12-31T16:00:00Z",
        )
        expired = wb.validate_cap12_xml(expired_xml, target_lane="broadcast_queue", now_utc=self.NOW)
        self.assertEqual(expired["trit"], -1)
        self.assertEqual(expired["code"], "ERR_CAP_VALIDATION_FAILED")

        # Unsigned alert fails closed (-1) when signature is required
        unsigned_xml = tor_xml.replace("<Signature ", "<NoSig ").replace("</Signature>", "</NoSig>")
        unsigned = wb.validate_cap12_xml(unsigned_xml, target_lane="broadcast_queue", now_utc=self.NOW)
        self.assertEqual(unsigned["trit"], -1)

        # Custom IpawsSignatureVerifier extension seam (fail-closed rejection)
        class RejectingPkiVerifier:
            def verify(self, xml_text: str, root: object) -> tuple[bool, str]:
                return False, "FEMA IPAWS-OPEN X.509 cert revoked (simulated PKI hook)"

        pki_denied = wb.validate_cap12_xml(
            tor_xml,
            target_lane="broadcast_queue",
            signature_verifier=RejectingPkiVerifier(),
            now_utc=self.NOW,
        )
        self.assertEqual(pki_denied["trit"], -1)
        self.assertTrue(any("revoked" in r for r in pki_denied["reasons"]))

        # XXE / DOCTYPE fails closed (-1)
        xxe_xml = '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe "bad">]><alert/>'
        xxe = wb.validate_cap12_xml(xxe_xml, target_lane="broadcast_queue", now_utc=self.NOW)
        self.assertEqual(xxe["trit"], -1)
        self.assertEqual(xxe["code"], "ERR_XML_ENTITY_FORBIDDEN")

        # 47 CFR 11.45 prohibited tone / SAME header fails closed (-1)
        fake_tone_xml = wb._sample_cap_xml(
            identifier="FAKE-1145",
            status="Actual",
            event="Alert with 853 Hz and 960 Hz dual-tone attention signal",
            same="TOR",
            expires="2026-12-31T18:00:00Z",
        )
        fake_tone = wb.validate_cap12_xml(fake_tone_xml, target_lane="broadcast_queue", now_utc=self.NOW)
        self.assertEqual(fake_tone["trit"], -1)
        self.assertEqual(fake_tone["code"], "ERR_FCC_11_45_PROHIBITED_TONE_OR_HEADER")

    def test_end_to_end_native_t81_airlock_demo(self) -> None:
        t81_bin = wb.resolve_t81_bin(os.environ.get("T81_BIN"))
        if not t81_bin.exists():
            self.skipTest(f"missing t81 binary: {t81_bin}")

        with tempfile.TemporaryDirectory(prefix="t81_eas_test_") as td:
            res = wb.run_eas_airlock_demo(t81_bin=t81_bin, out_dir=Path(td))

            # Hook eval (--trit-exit-codes: 0=Allow, 2=Defer, 1=Deny)
            self.assertEqual(res["hook_eval"]["allow_receipt_inspect"]["trit"], 1)
            self.assertEqual(res["hook_eval"]["allow_receipt_inspect"]["exit_code"], 0)
            self.assertEqual(res["hook_eval"]["defer_queue_stage"]["trit"], 0)
            self.assertEqual(res["hook_eval"]["defer_queue_stage"]["exit_code"], 2)
            self.assertEqual(res["hook_eval"]["deny_section_11_45_tone"]["trit"], -1)
            self.assertEqual(res["hook_eval"]["deny_section_11_45_tone"]["exit_code"], 1)

            # MCP commits (+1, 0, -1)
            self.assertEqual(res["mcp_commits"]["allow_rwt_log"]["trit"], 1)
            self.assertEqual(res["mcp_commits"]["defer_tor_translation"]["trit"], 0)
            self.assertEqual(res["mcp_commits"]["deny_transmitter_cfg"]["trit"], -1)

            # End-to-end quarantine, approval, rejection, replay-lock, and offline Ed25519 invariants
            for name, passed in res["invariants"].items():
                self.assertTrue(passed, f"invariant failed: {name}")

            # 47 CFR 11.35 / 11.61 inspection support artifacts
            out_dir = Path(td)
            self.assertTrue((out_dir / "EAS_INSPECTION_REPORT.md").exists())
            jsonl_lines = (out_dir / "eas_inspection_log.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(jsonl_lines), 4)


if __name__ == "__main__":
    unittest.main()
