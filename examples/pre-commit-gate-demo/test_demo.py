#!/usr/bin/env python3
"""Beat-by-beat tests for the Pre-Commit Gate Demo (drive_demo.py).

Run (requires a built `t81` CLI: `cmake --build build --target t81 -j4`):

    python3 -m unittest examples/pre-commit-gate-demo/test_demo.py -v

Every assertion exercises the real `t81 mcp serve` process; nothing is mocked.
"""

from __future__ import annotations

import base64
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import drive_demo as dd  # noqa: E402


def _resign_manifest(bundle_dir: Path) -> None:
    """Rewrite manifest + bundle link so only the Ed25519 check can catch a payload edit."""
    raw = (bundle_dir / "receipt_raw.json").read_bytes()
    bundle = json.loads((bundle_dir / "bundle.json").read_text())
    bundle["raw_sha3_512"] = dd.sha3_512(raw)
    bundle_bytes = (json.dumps(bundle, separators=(",", ":")) + "\n").encode()
    (bundle_dir / "bundle.json").write_bytes(bundle_bytes)
    (bundle_dir / "manifest.sha3-512").write_text(
        f"{dd.sha3_512(bundle_bytes)}  bundle.json\n{dd.sha3_512(raw)}  receipt_raw.json\n"
    )


class PreCommitGateDemoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        try:
            cls.t81 = dd.find_t81_bin()
        except FileNotFoundError as exc:
            raise unittest.SkipTest(str(exc))
        cls._td = tempfile.TemporaryDirectory(prefix="t81-gate-demo-test-")
        cls.out = Path(cls._td.name)
        cls.ev = dd.run_demo(cls.t81, cls.out, say=lambda *_a, **_k: None)
        cls.bundle = cls.out / "forensic_bundle"
        cls.artifact = cls.out / "artifact" / dd.TARGET_NAME
        cls.gate = cls.out / "gate_evidence.json"
        cls.policy_pin = cls.ev["acts"]["2_commit"]["policy_sha3_512"]

    @classmethod
    def tearDownClass(cls) -> None:
        cls._td.cleanup()

    def _verify(self, bundle: Path | None = None, **kw):
        return dd.verify_bundle_offline(
            bundle or self.bundle,
            artifact=kw.pop("artifact", self.artifact),
            gate_evidence=kw.pop("gate_evidence", self.gate),
            expected_policy_sha3_512=kw.pop("expected_policy_sha3_512", self.policy_pin),
        )

    # ---- TISC fixtures --------------------------------------------------- #

    def test_tisc_fixture_verdicts(self) -> None:
        tisc = self.ev["tisc"]
        self.assertEqual(tisc["valid_verdict"], "VERIFIED_OK")
        self.assertEqual(tisc["invalid_verdict"], "REJECT_UNVERIFIED_POLICY")
        self.assertNotEqual(tisc["valid_program_sha3_512"], tisc["invalid_program_sha3_512"])

    # ---- Act 1a / 1b ------------------------------------------------------ #

    def test_act1a_unapproved_digest_denied_before_live_write(self) -> None:
        a = self.ev["acts"]["1a_hash_not_allowlisted"]
        self.assertEqual((a["ok"], a["trit"], a["committed"]), (False, -1, False))
        self.assertEqual(a["code"], "ERR_POLICY_HASH_DENIED")
        self.assertTrue(a["auto_aborted"])
        self.assertFalse(a["signed"], "deny JSON carries no signature today")
        self.assertTrue(a["live_unchanged"])
        self.assertEqual(a["orphans"], [])

    def test_act1b_tisc_gate_denies_allowlisted_bytes(self) -> None:
        a = self.ev["acts"]["1b_tisc_gate_rejects"]
        self.assertEqual((a["ok"], a["trit"], a["committed"]), (False, -1, False))
        self.assertEqual(a["code"], "ERR_VM_VERIFY_FAILED")
        self.assertIn("REJECT_UNVERIFIED_POLICY", a["error"])
        self.assertTrue(a["auto_aborted"])
        self.assertFalse(a["signed"])
        self.assertTrue(a["live_unchanged"])
        self.assertEqual(a["orphans"], [])

    # ---- Act 2 ------------------------------------------------------------ #

    def test_act2_commit_seals_receipt_and_publishes(self) -> None:
        c = self.ev["acts"]["2_commit"]
        self.assertEqual((c["ok"], c["trit"], c["committed"]), (True, 1, True))
        self.assertTrue(c["signed"])
        self.assertIs(c["repeat_sha3_identical"], True)
        self.assertEqual(c["dualrail_fallback_count"], 0)
        self.assertTrue(c["vm_execution_receipt"].startswith("sha3-512:"))
        self.assertTrue(c["live_matches_candidate"])
        self.assertEqual(c["after_sha3_512"], dd.sha3_512(dd.CANDIDATE_BYTES))
        self.assertEqual(c["before_sha3_512"], dd.sha3_512(dd.LIVE_BYTES))
        self.assertEqual(c["orphans"], [])
        self.assertEqual(c["agent_id"], dd.AGENT_ID)

    def test_vm_receipt_is_deterministic_across_independent_sessions(self) -> None:
        with tempfile.TemporaryDirectory(prefix="t81-gate-demo-test2-") as td:
            ev2 = dd.run_demo(self.t81, Path(td), say=lambda *_a, **_k: None)
        self.assertEqual(
            ev2["acts"]["2_commit"]["vm_execution_receipt"],
            self.ev["acts"]["2_commit"]["vm_execution_receipt"],
        )
        self.assertEqual(
            ev2["acts"]["2_commit"]["commit_receipt"],
            self.ev["acts"]["2_commit"]["commit_receipt"],
        )

    # ---- Act 3 ------------------------------------------------------------ #

    def test_act3_genuine_bundle_passes_all_checks(self) -> None:
        r = self._verify()
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["code"], "VERIFIED")
        self.assertEqual(
            r["checks"],
            {
                "manifest": True,
                "bundle_links_receipt": True,
                "ed25519": True,
                "artifact": True,
                "gate_binding": True,
                "policy_pin": True,
            },
        )

    def test_act3_one_byte_flip_rejected(self) -> None:
        r = self.ev["acts"]["3_verify"]["tampered"]
        self.assertFalse(r["ok"])
        self.assertEqual(r["code"], "ERR_MANIFEST_DIGEST_MISMATCH")
        self.assertIn("ERR_RECEIPT_VERIFY_FAILED", r["all_failures"])

    def test_signature_check_fails_independently_of_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td) / "b"
            shutil.copytree(self.bundle, tdir)
            raw = json.loads((tdir / "receipt_raw.json").read_text())
            sig = bytearray(base64.b64decode(raw["ed25519_signature_b64"]))
            sig[0] ^= 0x01
            text = (tdir / "receipt_raw.json").read_text().replace(
                raw["ed25519_signature_b64"], base64.b64encode(bytes(sig)).decode()
            )
            (tdir / "receipt_raw.json").write_text(text)
            _resign_manifest(tdir)
            r = self._verify(tdir)
        self.assertFalse(r["ok"])
        self.assertTrue(r["checks"]["manifest"] and r["checks"]["bundle_links_receipt"])
        self.assertFalse(r["checks"]["ed25519"])
        self.assertEqual(r["all_failures"], ["ERR_RECEIPT_VERIFY_FAILED"])

    def test_missing_signature_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td) / "b"
            shutil.copytree(self.bundle, tdir)
            raw = json.loads((tdir / "receipt_raw.json").read_text())
            text = (tdir / "receipt_raw.json").read_text().replace(
                f',"ed25519_signature_b64":"{raw["ed25519_signature_b64"]}"', ',"ed25519_signature_b64":""'
            )
            (tdir / "receipt_raw.json").write_text(text)
            _resign_manifest(tdir)
            r = self._verify(tdir)
        self.assertFalse(r["ok"])
        self.assertIn("ERR_MISSING_SIGNATURE", r["all_failures"])

    def test_artifact_flip_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / dd.TARGET_NAME
            data = bytearray(self.artifact.read_bytes())
            data[10] ^= 0x01
            bad.write_bytes(bytes(data))
            r = self._verify(artifact=bad)
        self.assertEqual(r["all_failures"], ["ERR_ARTIFACT_DIGEST_MISMATCH"])

    def test_forged_vm_receipt_breaks_gate_binding(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ge = json.loads(self.gate.read_text())
            ge["vm_execution_receipt"] = dd.sha3_512(b"forged")
            forged = Path(td) / "gate_evidence.json"
            forged.write_text(json.dumps(ge))
            r = self._verify(gate_evidence=forged)
        self.assertEqual(r["all_failures"], ["ERR_GATE_BINDING_MISMATCH"])

    def test_wrong_policy_pin_rejected(self) -> None:
        r = self._verify(expected_policy_sha3_512=dd.sha3_512(b"other policy"))
        self.assertEqual(r["all_failures"], ["ERR_POLICY_DIGEST_MISMATCH"])

    def test_duplicate_payload_key_rejected(self) -> None:
        import contextlib
        import io

        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td) / "b"
            shutil.copytree(self.bundle, tdir)
            raw_path = tdir / "receipt_raw.json"
            raw_text = raw_path.read_text(encoding="utf-8").rstrip()
            assert raw_text.endswith("}")
            injected = (
                raw_text[:-1]
                + ',"payload":{"authority":{"policy_sha3_512":"forged","verdict":"Allow"},'
                '"evidence":{"after_sha3_512":"forged","before_sha3_512":"forged",'
                '"commit_receipt":"forged","state_c_ref":"forged"},'
                '"meaning":{"agent_id":"spoofed"}}}\n'
            )
            raw_path.write_text(injected, encoding="utf-8")
            _resign_manifest(tdir)

            r = self._verify(tdir)
            self.assertFalse(r["ok"])
            self.assertEqual(r["code"], "ERR_BUNDLE_UNREADABLE")
            self.assertIn("Duplicate JSON key rejected: payload", r.get("error", ""))

            with contextlib.redirect_stdout(io.StringIO()):
                rc = dd.main(
                    [
                        "--verify-bundle", str(tdir),
                        "--artifact", str(self.artifact),
                        "--gate-evidence", str(self.gate),
                        "--expected-policy-sha3-512", self.policy_pin,
                    ]
                )
            self.assertEqual(rc, 1)

    def test_cli_verify_bundle_exit_codes(self) -> None:
        argv = [
            "--verify-bundle", str(self.bundle),
            "--artifact", str(self.artifact),
            "--gate-evidence", str(self.gate),
            "--expected-policy-sha3-512", self.policy_pin,
        ]
        import contextlib
        import io

        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(dd.main(argv), 0)
            tampered = self.out / "forensic_bundle_tampered"
            self.assertEqual(dd.main(["--verify-bundle", str(tampered)]), 1)


if __name__ == "__main__":
    unittest.main()
