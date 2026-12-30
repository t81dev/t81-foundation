"""Contract-lock tests for docs/governance/SUBSTRATE_CONTRACTS.json."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
SDK_PYTHON = REPO_ROOT / "sdk" / "python"
if str(SDK_PYTHON) not in sys.path:
    sys.path.insert(0, str(SDK_PYTHON))

import t81  # noqa: E402

CONTRACTS_PATH = REPO_ROOT / "docs" / "governance" / "SUBSTRATE_CONTRACTS.json"
API_LOCK_PATH = REPO_ROOT / "docs" / "governance" / "PUBLIC_API_LOCK.json"
PYPROJECT_PATH = REPO_ROOT / "pyproject.toml"
AIRLOCK_POLICY = REPO_ROOT / "examples" / "agent-airlock-kit" / "axion_root.apl"
T81_BIN = Path(os.environ.get("T81_BIN", str(REPO_ROOT / "build" / "t81")))


class TestSubstrateContracts(unittest.TestCase):
    def setUp(self) -> None:
        self.contracts = json.loads(CONTRACTS_PATH.read_text(encoding="utf-8"))

    def test_version_alignment_across_lock_and_sdk(self) -> None:
        self.assertEqual(self.contracts["schema"], "t81.substrate-contracts.v1")
        ver = self.contracts["substrate_version"]
        api_lock = json.loads(API_LOCK_PATH.read_text(encoding="utf-8"))
        self.assertEqual(api_lock["version"], ver)
        self.assertEqual(t81.__version__, ver)
        pyproject_txt = PYPROJECT_PATH.read_text(encoding="utf-8")
        m = re.search(r'^version\s*=\s*"([^"]+)"', pyproject_txt, re.MULTILINE)
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1), ver)

    def test_python_sdk_exports_present(self) -> None:
        for symbol in self.contracts["python_sdk_exports"]:
            self.assertTrue(
                hasattr(t81, symbol),
                f"locked Python SDK symbol missing from t81: {symbol}",
            )

    def test_live_cli_contracts_match_manifest_and_airlock_policy(self) -> None:
        if not T81_BIN.exists():
            self.skipTest(f"t81 binary not built at {T81_BIN}")

        # 1. t81 env doctor --smoke --json
        doc = subprocess.run(
            [str(T81_BIN), "env", "doctor", "--smoke", "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(doc.returncode, 0, (doc.stdout, doc.stderr))
        doc_json = json.loads(doc.stdout)
        doc_spec = self.contracts["cli_json_contracts"]["doctor_smoke"]
        self.assertEqual(doc_json["schema"], doc_spec["schema"])
        check_ids = {c["id"] for c in doc_json["checks"]}
        for req_id in doc_spec["required_checks"]:
            self.assertIn(req_id, check_ids)

        # 2. t81 receipt verify-envelope against airlock starter policy (quarantine-classical)
        env_spec = self.contracts["cli_json_contracts"]["sig_envelope_verify"]
        fixture_dir = REPO_ROOT / "tests" / "fixtures" / "receipt_crypto"
        payload_path = fixture_dir / "payload.bin"
        pubkey_path = fixture_dir / "ed25519_pub.pem"
        classical_env = t81.SignatureEnvelope.from_legacy_ed25519(
            payload_sha3_512="sha3-512:cc56185e3ebe1b546917cb65d7e67bd2a1cc40461454240b747d41b4b700ca89db55efe180f2b4d1b9fb606e9f6fdde97975d71f0267f84586d6dc60f0b3950a",
            key_id="airlock-test-ed25519",
            sig_b64="BGHKt/TyeRPMLM52srKosERTfrdGURbkU4/TcsOOIbOACR5MukhfqqPCpWdYUGzquUQ3Qu9i4Z/S2oqww6VzAQ==",
            ed25519_verified=False,
        ).to_dict()
        self.assertEqual(classical_env["schema"], env_spec["input_schema"])

        with tempfile.TemporaryDirectory() as td:
            env_file = Path(td) / "classical_env.json"
            env_file.write_text(json.dumps(classical_env), encoding="utf-8")
            res = subprocess.run(
                [
                    str(T81_BIN),
                    "receipt",
                    "verify-envelope",
                    "--envelope",
                    str(env_file),
                    "--payload",
                    str(payload_path),
                    "--pubkey",
                    f"airlock-test-ed25519={pubkey_path}",
                    "--policy",
                    str(AIRLOCK_POLICY),
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                res.returncode,
                self.contracts["ternary_exit_codes"]["quarantine_or_defer_trit_0"],
                (res.stdout, res.stderr),
            )
            out = json.loads(res.stdout)
            self.assertEqual(out["schema"], env_spec["output_schema"])
            self.assertEqual(out["trit"], 0)
            self.assertEqual(out["policy_mode"], "quarantine-classical")
            self.assertEqual(out["policy_source"], "axion_root.apl")

        # 3. External consumer template preflight script passes live
        ext_script = REPO_ROOT / "examples" / "external-consumer-template" / "verify_substrate.py"
        env_vars = dict(os.environ)
        env_vars["PYTHONPATH"] = str(SDK_PYTHON)
        env_vars["T81_BIN"] = str(T81_BIN)
        ext = subprocess.run(
            [sys.executable, str(ext_script)],
            capture_output=True,
            text=True,
            env=env_vars,
            check=False,
        )
        self.assertEqual(ext.returncode, 0, (ext.stdout, ext.stderr))
        self.assertTrue(json.loads(ext.stdout)["ok"])

        # 4. Native C++ `t81 receipt verify-packet` against checked-in sample_packet
        pkt_spec = self.contracts["cli_json_contracts"]["dec004_eval_packet"]
        sample_pkt = (
            REPO_ROOT / "examples" / "research" / "dec004-second-frontier-eval" / "sample_packet"
        )
        pkt_res = subprocess.run(
            [str(T81_BIN), "receipt", "verify-packet", "--packet", str(sample_pkt), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(pkt_res.returncode, 0, (pkt_res.stdout, pkt_res.stderr))
        pkt_json = json.loads(pkt_res.stdout)
        self.assertEqual(pkt_json["schema"], pkt_spec["verify_schema"])
        self.assertTrue(pkt_json["ok"] and pkt_json["trit"] == 1)


if __name__ == "__main__":
    unittest.main()
