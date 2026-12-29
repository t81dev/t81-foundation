"""Tests for offline federated multi-agent handoff bundles (RFC-00D0 + RFC-00D4-PQC)."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
T81_BIN = Path(os.environ.get("T81_BIN", str(REPO_ROOT / "build" / "t81")))
SDK_PYTHON = REPO_ROOT / "sdk" / "python"
if str(SDK_PYTHON) not in sys.path:
    sys.path.insert(0, str(SDK_PYTHON))

from t81 import (  # noqa: E402
    ServiceDescriptor,
    ServiceEndpoint,
    create_federated_handoff,
    verify_federated_handoff,
)
from t81.crypto_agility import OpenSslPqcBackend  # noqa: E402


class TestFederatedHandoff(unittest.TestCase):
    def setUp(self) -> None:
        self.src_desc = ServiceDescriptor.create(
            "agent-a-workspace",
            [ServiceEndpoint("127.0.0.1", 8181, "tcp")],
            namespace="repo-alpha",
        )
        self.dst_desc = ServiceDescriptor.create(
            "agent-b-workspace",
            [ServiceEndpoint("127.0.0.1", 8182, "tcp")],
            namespace="repo-beta",
        )

    def test_hybrid_pqc_handoff_verification_and_tamper_rejection(self) -> None:
        backend = OpenSslPqcBackend()
        avail = backend.available_algorithms()
        if not {"ed25519", "ml-dsa-65"}.issubset(avail):
            self.skipTest(f"OpenSSL 3.5+ ML-DSA-65 not available (found: {sorted(avail)})")

        kp_ed = backend.generate_keypair("ed25519")
        kp_ml = backend.generate_keypair("ml-dsa-65")
        pubs = {
            kp_ed.key_id: kp_ed.public_key_pem,
            kp_ml.key_id: kp_ml.public_key_pem,
        }

        bundle = create_federated_handoff(
            source_descriptor=self.src_desc,
            target_descriptor=self.dst_desc,
            receipt_refs=["a" * 64],
            keypairs=[kp_ed, kp_ml],
            elevation_grant_ref="b" * 64,
            summary="verified handoff from repo-alpha to repo-beta",
            backend=backend,
        )

        # 1. Valid hybrid bundle passes require-hybrid-pqc (+1)
        ok_res = verify_federated_handoff(
            bundle, public_keys=pubs, policy_mode="require-hybrid-pqc", backend=backend
        )
        self.assertTrue(ok_res.ok)
        self.assertEqual(ok_res.trit, 1)
        self.assertEqual(ok_res.verified_algs, ("ed25519", "ml-dsa-65"))
        self.assertEqual(ok_res.source_service_id, self.src_desc.service_id)
        self.assertEqual(ok_res.target_service_id, self.dst_desc.service_id)

        # 2. Tampering any field fails closed with ERR_HANDOFF_TAMPERED (-1)
        tampered = copy.deepcopy(bundle)
        tampered["summary"] = "tampered summary"
        bad_res = verify_federated_handoff(
            tampered, public_keys=pubs, policy_mode="require-hybrid-pqc", backend=backend
        )
        self.assertFalse(bad_res.ok)
        self.assertEqual(bad_res.trit, -1)
        self.assertEqual(bad_res.code, "ERR_HANDOFF_TAMPERED")

        # 3. Classical-only bundle quarantines (trit=0) under quarantine-classical
        classical_bundle = create_federated_handoff(
            source_descriptor=self.src_desc,
            target_descriptor=self.dst_desc,
            receipt_refs=["c" * 64],
            keypairs=[kp_ed],
            backend=backend,
        )
        q_res = verify_federated_handoff(
            classical_bundle,
            public_keys=pubs,
            policy_mode="quarantine-classical",
            backend=backend,
        )
        self.assertFalse(q_res.ok)
        self.assertEqual(q_res.trit, 0)
        self.assertEqual(q_res.verdict, "quarantine")

        # 4. Classical-only bundle denied (-1) under require-hybrid-pqc
        d_res = verify_federated_handoff(
            classical_bundle,
            public_keys=pubs,
            policy_mode="require-hybrid-pqc",
            backend=backend,
        )
        self.assertEqual(d_res.trit, -1)

        # 5. Native C++ CLI `t81 receipt verify-handoff` cross-verification
        if T81_BIN.exists():
            with tempfile.TemporaryDirectory() as td:
                hybrid_f = Path(td) / "hybrid.json"
                hybrid_f.write_text(json.dumps(bundle), encoding="utf-8")
                c_ok = subprocess.run(
                    [
                        str(T81_BIN), "receipt", "verify-handoff",
                        "--bundle", str(hybrid_f),
                        "--policy-mode", "require-hybrid-pqc",
                        "--json",
                    ],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(c_ok.returncode, 0, (c_ok.stdout, c_ok.stderr))
                out_ok = json.loads(c_ok.stdout)
                self.assertTrue(out_ok["ok"] and out_ok["trit"] == 1)
                self.assertEqual(out_ok["source_service_id"], self.src_desc.service_id)

                classical_f = Path(td) / "classical.json"
                classical_f.write_text(json.dumps(classical_bundle), encoding="utf-8")
                c_q = subprocess.run(
                    [
                        str(T81_BIN), "receipt", "verify-handoff",
                        "--bundle", str(classical_f),
                        "--policy-mode", "quarantine-classical",
                        "--json",
                    ],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(c_q.returncode, 2, c_q.stdout)
                self.assertEqual(json.loads(c_q.stdout)["trit"], 0)

                c_d = subprocess.run(
                    [
                        str(T81_BIN), "receipt", "verify-handoff",
                        "--bundle", str(classical_f),
                        "--policy-mode", "require-hybrid-pqc",
                        "--json",
                    ],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(c_d.returncode, 1, c_d.stdout)
                self.assertEqual(json.loads(c_d.stdout)["trit"], -1)

                # 6. RFC-00D4-PQC Phase C: axion_root.apl crypto-epoch floor & verify-envelope CLI
                apl_hybrid = Path(td) / "axion_root.apl"
                apl_hybrid.write_text(
                    '(policy (require-axion-event (reason "crypto-epoch:require-hybrid-pqc")))\n',
                    encoding="utf-8",
                )
                # --policy-mode permissive-classical must NOT weaken axion_root.apl floor
                c_floor = subprocess.run(
                    [
                        str(T81_BIN), "receipt", "verify-handoff",
                        "--bundle", str(classical_f),
                        "--policy", str(apl_hybrid),
                        "--policy-mode", "permissive-classical",
                        "--json",
                    ],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(c_floor.returncode, 1, c_floor.stdout)
                floor_out = json.loads(c_floor.stdout)
                self.assertEqual(floor_out["trit"], -1)
                self.assertEqual(floor_out["policy_mode"], "require-hybrid-pqc")
                self.assertEqual(floor_out["policy_source"], "axion_root.apl(floor)")

                # Standalone `t81 receipt verify-envelope` on hybrid + classical envelopes
                env_hybrid_f = Path(td) / "env_hybrid.json"
                env_hybrid_f.write_text(
                    json.dumps(bundle["signature_envelope"]), encoding="utf-8"
                )
                c_env_ok = subprocess.run(
                    [
                        str(T81_BIN), "receipt", "verify-envelope",
                        "--envelope", str(env_hybrid_f),
                        "--policy", str(apl_hybrid),
                        "--json",
                    ],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(c_env_ok.returncode, 0, (c_env_ok.stdout, c_env_ok.stderr))
                env_ok = json.loads(c_env_ok.stdout)
                self.assertTrue(env_ok["ok"] and env_ok["trit"] == 1)
                self.assertEqual(env_ok["schema"], "t81.sig-envelope-verify.v1")
                self.assertEqual(env_ok["policy_source"], "axion_root.apl")

                env_classical_f = Path(td) / "env_classical.json"
                env_classical_f.write_text(
                    json.dumps(classical_bundle["signature_envelope"]), encoding="utf-8"
                )
                c_env_q = subprocess.run(
                    [
                        str(T81_BIN), "receipt", "verify-envelope",
                        "--envelope", str(env_classical_f),
                        "--json",
                    ],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(c_env_q.returncode, 2, c_env_q.stdout)
                self.assertEqual(json.loads(c_env_q.stdout)["trit"], 0)

                # Invalid crypto-epoch directive in axion_root.apl must fail closed
                apl_bad = Path(td) / "axion_bad.apl"
                apl_bad.write_text(
                    '(policy (require-axion-event (reason "crypto-epoch:invalid-epoch")))\n',
                    encoding="utf-8",
                )
                c_bad = subprocess.run(
                    [
                        str(T81_BIN), "receipt", "verify-envelope",
                        "--envelope", str(env_hybrid_f),
                        "--policy", str(apl_bad),
                        "--json",
                    ],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(c_bad.returncode, 1, c_bad.stdout)
                self.assertEqual(json.loads(c_bad.stdout)["code"], "ERR_INVALID_POLICY_MODE")

    def test_malformed_and_tampered_descriptor_fail_closed(self) -> None:
        res = verify_federated_handoff({"schema": "wrong"}, public_keys={})
        self.assertFalse(res.ok)
        self.assertEqual(res.code, "ERR_UNSUPPORTED_SCHEMA")


if __name__ == "__main__":
    unittest.main()
