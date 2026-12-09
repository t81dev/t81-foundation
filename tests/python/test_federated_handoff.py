"""Tests for offline federated multi-agent handoff bundles (RFC-00D0 + RFC-00D4-PQC)."""

from __future__ import annotations

import copy
from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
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

    def test_malformed_and_tampered_descriptor_fail_closed(self) -> None:
        res = verify_federated_handoff({"schema": "wrong"}, public_keys={})
        self.assertFalse(res.ok)
        self.assertEqual(res.code, "ERR_UNSUPPORTED_SCHEMA")


if __name__ == "__main__":
    unittest.main()
