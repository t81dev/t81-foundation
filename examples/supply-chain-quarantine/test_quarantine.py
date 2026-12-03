#!/usr/bin/env python3
"""Unit tests for the Supply-Chain Quarantine demo and offline bundle inspector.

Run (requires a built `t81` CLI: `cmake --build build --target t81 -j4`):

    python3 -m unittest examples/supply-chain-quarantine/test_quarantine.py -v
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import inspect_bundle as ib  # noqa: E402
import quarantine_gate as qg  # noqa: E402


class SupplyChainQuarantineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        try:
            cls.t81 = qg.find_t81_bin()
        except FileNotFoundError as exc:
            raise unittest.SkipTest(str(exc))
        cls._td = tempfile.TemporaryDirectory(prefix="t81-quarantine-test-")
        cls.out = Path(cls._td.name)
        cls.ev = qg.run_quarantine_demo(cls.t81, cls.out, say=lambda *_a, **_k: None)
        cls.bundle = cls.out / "forensic_bundle"
        cls.gate_evidence = cls.out / "gate_evidence.json"

    @classmethod
    def tearDownClass(cls) -> None:
        cls._td.cleanup()

    def test_act1_rogue_weight_quarantined(self) -> None:
        a = self.ev["acts"]["1_rogue_weight_quarantine"]
        self.assertEqual((a["ok"], a["trit"], a["committed"]), (False, -1, False))
        self.assertEqual(a["code"], "ERR_SBDR1T2D_POLICY_DENIED")
        self.assertTrue(a["auto_aborted"])
        self.assertFalse(a["signed"])
        self.assertTrue(a["live_unchanged"])
        self.assertEqual(a["orphans"], [])

    def test_act2_unverified_graph_blocked(self) -> None:
        a = self.ev["acts"]["2_unverified_graph_block"]
        self.assertEqual((a["ok"], a["trit"], a["committed"]), (False, -1, False))
        self.assertEqual(a["code"], "ERR_VM_VERIFY_FAILED")
        self.assertIn("REJECT_UNVERIFIED_POLICY", a["error"])
        self.assertTrue(a["auto_aborted"])
        self.assertFalse(a["signed"])
        self.assertTrue(a["live_unchanged"])
        self.assertEqual(a["orphans"], [])

    def test_act3_verified_promotion_and_seal(self) -> None:
        a = self.ev["acts"]["3_verified_promotion"]
        self.assertEqual((a["ok"], a["trit"], a["committed"]), (True, 1, True))
        self.assertTrue(a["signed"])
        self.assertIs(a["repeat_sha3_identical"], True)
        self.assertEqual(a["dualrail_fallback_count"], 0)
        self.assertEqual(a["dualrail_sparse128_blocks_skipped"], 3)
        self.assertTrue(str(a["vm_execution_receipt"]).startswith("sha3-512:"))
        self.assertTrue(a["live_matches_approved"])
        self.assertEqual(a["before_sha3_512"], qg.sha3_512(qg.LIVE_MANIFEST))
        self.assertEqual(a["after_sha3_512"], qg.sha3_512(qg.APPROVED_MANIFEST))
        self.assertEqual(a["orphans"], [])
        self.assertTrue((self.bundle / "bundle.json").is_file())
        self.assertTrue((self.bundle / "receipt_raw.json").is_file())
        self.assertTrue((self.bundle / "manifest.sha3-512").is_file())

    def test_inspector_passes_genuine_bundle_and_generates_html(self) -> None:
        html_out = self.out / "audit_card.html"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = ib.main([str(self.bundle), "--html", str(html_out)])
        self.assertEqual(rc, 0)
        term = buf.getvalue()
        self.assertIn("T81 Offline Receipt Inspector — PASS", term)
        self.assertIn(qg.AGENT_ID, term)

        self.assertTrue(html_out.is_file())
        doc = html_out.read_text(encoding="utf-8")
        self.assertIn("<!DOCTYPE html>", doc)
        self.assertIn("PASS", doc)
        self.assertIn("Scope Boundary (Signed vs. Unsigned)", doc)
        self.assertIn(qg.AGENT_ID, doc)
        self.assertIn(self.ev["acts"]["3_verified_promotion"]["vm_execution_receipt"], doc)
        self.assertIn(self.ev["tisc"]["pure_compute_program_sha3_512"], doc)

    def test_inspector_rejects_one_byte_flip_in_receipt_raw(self) -> None:
        with tempfile.TemporaryDirectory(prefix="t81-quarantine-tamper-") as td:
            tamper_dir = Path(td) / "forensic_bundle"
            shutil.copytree(self.bundle, tamper_dir)
            raw_path = tamper_dir / "receipt_raw.json"
            data = bytearray(raw_path.read_bytes())
            idx = data.find(b'"after_sha3_512":"sha3-512:') + len(b'"after_sha3_512":"sha3-512:') + 4
            data[idx] ^= 0x01
            raw_path.write_bytes(bytes(data))

            html_fail = Path(td) / "audit_fail.html"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = ib.main(
                    [
                        str(tamper_dir),
                        "--gate-evidence",
                        str(self.gate_evidence),
                        "--html",
                        str(html_fail),
                    ]
                )
            self.assertEqual(rc, 1)
            self.assertIn("T81 Offline Receipt Inspector — FAIL", buf.getvalue())
            self.assertIn("FAIL", html_fail.read_text(encoding="utf-8"))

            rep = ib.inspect_bundle(tamper_dir, gate_evidence_path=self.gate_evidence)
            self.assertFalse(rep["ok"])
            self.assertIn("ERR_MANIFEST_DIGEST_MISMATCH", rep["failures"])
            self.assertIn("ERR_RECEIPT_VERIFY_FAILED", rep["failures"])

    def test_inspector_catches_forged_sidecar_gate_evidence(self) -> None:
        with tempfile.TemporaryDirectory(prefix="t81-quarantine-forged-ge-") as td:
            ge = json.loads(self.gate_evidence.read_text(encoding="utf-8"))
            ge["sbdr_sha3_512"] = qg.sha3_512(b"forged-weight-blob")
            forged = Path(td) / "gate_evidence.json"
            forged.write_text(json.dumps(ge), encoding="utf-8")
            rep = ib.inspect_bundle(self.bundle, gate_evidence_path=forged)
            self.assertFalse(rep["ok"])
            self.assertEqual(rep["failures"], ["ERR_GATE_BINDING_MISMATCH"])

    def test_inspector_rejects_duplicate_payload_key(self) -> None:
        with tempfile.TemporaryDirectory(prefix="t81-quarantine-dup-key-") as td:
            dup_dir = Path(td) / "forensic_bundle"
            shutil.copytree(self.bundle, dup_dir)
            raw_path = dup_dir / "receipt_raw.json"
            raw_text = raw_path.read_text(encoding="utf-8").rstrip()
            assert raw_text.endswith("}")
            # Inject a trailing duplicate "payload" key while leaving the signed payload + sig intact.
            injected = (
                raw_text[:-1]
                + ',"payload":{"authority":{"policy_sha3_512":"forged","verdict":"Allow"},'
                '"evidence":{"after_sha3_512":"forged","before_sha3_512":"forged",'
                '"commit_receipt":"forged","state_c_ref":"forged"},'
                '"meaning":{"agent_id":"spoofed"}}}\n'
            )
            raw_path.write_text(injected, encoding="utf-8")

            # Re-seal bundle.json and manifest.sha3-512 so only strict JSON parsing blocks smuggling.
            raw_bytes = raw_path.read_bytes()
            bundle = json.loads((dup_dir / "bundle.json").read_text(encoding="utf-8"))
            bundle["raw_sha3_512"] = qg.sha3_512(raw_bytes)
            bundle_bytes = (json.dumps(bundle, separators=(",", ":")) + "\n").encode("utf-8")
            (dup_dir / "bundle.json").write_bytes(bundle_bytes)
            (dup_dir / "manifest.sha3-512").write_text(
                f"{qg.sha3_512(bundle_bytes)}  bundle.json\n"
                f"{qg.sha3_512(raw_bytes)}  receipt_raw.json\n",
                encoding="utf-8",
            )

            rep = ib.inspect_bundle(dup_dir, gate_evidence_path=self.gate_evidence)
            self.assertFalse(rep["ok"])
            self.assertEqual(rep["status"], "FAIL")
            self.assertIn("ERR_BUNDLE_UNREADABLE", rep["failures"])
            self.assertIn("Duplicate JSON key rejected: payload", rep.get("error", ""))

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = ib.main([str(dup_dir), "--gate-evidence", str(self.gate_evidence)])
            self.assertEqual(rc, 1)
            self.assertIn("T81 Offline Receipt Inspector — FAIL", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
