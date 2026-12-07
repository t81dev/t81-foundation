"""Unit tests for t81.crypto_agility (RFC-00D4 PQC agility & epoch policy)."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sdk" / "python"))

from t81.crypto_agility import (  # noqa: E402
    CryptoEpochPolicy,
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


if __name__ == "__main__":
    unittest.main()
