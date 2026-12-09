"""Unit tests for t81.crypto_agility (RFC-00D4 PQC agility & epoch policy)."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sdk" / "python"))

from t81.crypto_agility import (  # noqa: E402
    CryptoEpochPolicy,
    OpenSslPqcBackend,
    SCHEMA_SIG_ENVELOPE_V1,
    SignatureEntry,
    SignatureEnvelope,
)

SAMPLE_SHA = "sha3-512:" + ("a" * 128)


class TestCryptoAgility(unittest.TestCase):
    def test_legacy_ed25519_across_policy_modes(self) -> None:
        env = SignatureEnvelope.from_legacy_ed25519(
            payload_sha3_512=SAMPLE_SHA,
            key_id="k-ed25519-1",
            sig_b64="AAAA",
            ed25519_verified=True,
        )
        as_dict = env.to_dict()
        self.assertEqual(as_dict["schema"], SCHEMA_SIG_ENVELOPE_V1)
        self.assertTrue(as_dict["envelope_sha3_512"].startswith("sha3-512:"))

        self.assertEqual(CryptoEpochPolicy("permissive-classical").evaluate(env).verdict_trit, 1)
        q = CryptoEpochPolicy("quarantine-classical").evaluate(env)
        self.assertEqual(q.verdict_trit, 0)
        self.assertEqual(q.verdict, "quarantine")
        self.assertEqual(CryptoEpochPolicy("require-hybrid-pqc").evaluate(env).verdict_trit, -1)
        self.assertEqual(CryptoEpochPolicy("require-hash-based-pqc").evaluate(env).verdict_trit, -1)

    def test_hybrid_ed25519_plus_ml_dsa_65(self) -> None:
        env = SignatureEnvelope(
            payload_sha3_512=SAMPLE_SHA,
            signatures=(
                SignatureEntry("ed25519", "k-ed-1", "AAAA", True),
                SignatureEntry("ml-dsa-65", "k-mldsa-1", "BBBB", True),
            ),
        )
        self.assertEqual(CryptoEpochPolicy("quarantine-classical").evaluate(env).verdict_trit, 1)
        self.assertEqual(CryptoEpochPolicy("require-hybrid-pqc").evaluate(env).verdict_trit, 1)
        # Lattice PQC alone does not satisfy hash-based-only policy
        self.assertEqual(CryptoEpochPolicy("require-hash-based-pqc").evaluate(env).verdict_trit, -1)

    def test_hybrid_ed25519_plus_slh_dsa_shake_256f(self) -> None:
        env = SignatureEnvelope(
            payload_sha3_512=SAMPLE_SHA,
            signatures=(
                SignatureEntry("ed25519", "k-ed-1", "AAAA", True),
                SignatureEntry("slh-dsa-shake-256f", "k-slh-1", "CCCC", True),
            ),
        )
        self.assertEqual(CryptoEpochPolicy("require-hybrid-pqc").evaluate(env).verdict_trit, 1)
        self.assertEqual(CryptoEpochPolicy("require-hash-based-pqc").evaluate(env).verdict_trit, 1)

    def test_fail_closed_on_unverified_or_unapproved_algorithms(self) -> None:
        # Unverified co-signature fails closed even if Ed25519 passed
        unverified = SignatureEnvelope(
            payload_sha3_512=SAMPLE_SHA,
            signatures=(
                SignatureEntry("ed25519", "k-ed-1", "AAAA", True),
                SignatureEntry("ml-dsa-65", "k-mldsa-1", "BBBB", False),
            ),
        )
        v1 = CryptoEpochPolicy("permissive-classical").evaluate(unverified)
        self.assertEqual(v1.verdict_trit, -1)
        self.assertIn("signature_verification_failed:ml-dsa-65", v1.reason)

        # Custom / unapproved algorithms are rejected fail-closed
        unapproved = SignatureEnvelope(
            payload_sha3_512=SAMPLE_SHA,
            signatures=(SignatureEntry("custom-ternary-sig", "k-x", "DDDD", True),),
        )
        v2 = CryptoEpochPolicy("permissive-classical").evaluate(unapproved)
        self.assertEqual(v2.verdict_trit, -1)
        self.assertIn("unapproved_signature_algorithm", v2.reason)

        # Empty signature list fails closed
        empty = SignatureEnvelope(payload_sha3_512=SAMPLE_SHA, signatures=())
        self.assertEqual(CryptoEpochPolicy("permissive-classical").evaluate(empty).verdict_trit, -1)

        # Unapproved hash algorithm rejected at envelope construction
        with self.assertRaises(ValueError):
            SignatureEnvelope(payload_sha3_512=SAMPLE_SHA, signatures=(), hash_alg="sha1")

    def test_real_openssl_hybrid_ml_dsa_65_and_slh_dsa_256f(self) -> None:
        backend = OpenSslPqcBackend()
        avail = backend.available_algorithms()
        if not {"ed25519", "ml-dsa-65", "slh-dsa-shake-256f"}.issubset(avail):
            self.skipTest(f"OpenSSL 3.5+ FIPS 204/205 not available (found: {sorted(avail)})")

        payload = b'{"meaning":{"action":"tx_commit"},"evidence":{"ok":true},"authority":{"verdict":"Allow"}}'
        kp_ed = backend.generate_keypair("ed25519")
        kp_ml = backend.generate_keypair("ml-dsa-65")
        kp_slh = backend.generate_keypair("slh-dsa-shake-256f")
        pubs = {
            kp_ed.key_id: kp_ed.public_key_pem,
            kp_ml.key_id: kp_ml.public_key_pem,
            kp_slh.key_id: kp_slh.public_key_pem,
        }

        # 1. Real Ed25519 + ML-DSA-65 hybrid envelope passes require-hybrid-pqc (+1)
        env_ml = backend.sign_hybrid_envelope(payload, [kp_ed, kp_ml])
        ver_ml = backend.verify_hybrid_envelope(payload, env_ml, pubs)
        res_ml = CryptoEpochPolicy("require-hybrid-pqc").evaluate(ver_ml)
        self.assertEqual(res_ml.verdict_trit, 1)
        self.assertEqual(res_ml.verified_algs, ("ed25519", "ml-dsa-65"))

        # 2. Tampering 1 byte of payload fails closed (-1)
        bad_ml = backend.verify_hybrid_envelope(payload + b" ", env_ml, pubs)
        self.assertEqual(CryptoEpochPolicy("require-hybrid-pqc").evaluate(bad_ml).verdict_trit, -1)

        # 3. Real Ed25519 + SLH-DSA-SHAKE-256f passes require-hash-based-pqc (+1)
        env_slh = backend.sign_hybrid_envelope(payload, [kp_ed, kp_slh])
        ver_slh = backend.verify_hybrid_envelope(payload, env_slh, pubs)
        res_slh = CryptoEpochPolicy("require-hash-based-pqc").evaluate(ver_slh)
        self.assertEqual(res_slh.verdict_trit, 1)
        self.assertEqual(res_slh.verified_algs, ("ed25519", "slh-dsa-shake-256f"))


if __name__ == "__main__":
    unittest.main()
