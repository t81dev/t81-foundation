"""Unit tests for the narrow RFC-00D0 Base-81 service descriptor & resolver seed."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
SDK_PYTHON = REPO_ROOT / "sdk" / "python"
if str(SDK_PYTHON) not in sys.path:
    sys.path.insert(0, str(SDK_PYTHON))

from t81.base81_resolver import (  # noqa: E402
    DeterministicResolver,
    ServiceDescriptor,
    ServiceEndpoint,
    derive_base81_service_id,
    is_valid_base81_service_id,
)


class TestRfc00D0Base81Resolver(unittest.TestCase):
    def test_deterministic_base81_id_derivation(self) -> None:
        sid1 = derive_base81_service_id("canonfs-sync", "prod")
        sid2 = derive_base81_service_id("canonfs-sync", "prod")
        sid3 = derive_base81_service_id("canonfs-sync", "staging")
        self.assertEqual(sid1, sid2)
        self.assertNotEqual(sid1, sid3)
        self.assertTrue(is_valid_base81_service_id(sid1))
        self.assertFalse(is_valid_base81_service_id("bad:123"))

    def test_deterministic_resolution_tie_breaking_and_replay(self) -> None:
        ep_b = ServiceEndpoint("10.0.0.2", 8181, "tcp", priority=10, weight=50)
        ep_a = ServiceEndpoint("10.0.0.1", 8181, "tcp", priority=10, weight=100)
        ep_backup = ServiceEndpoint("10.0.0.3", 8181, "tcp", priority=20, weight=200)

        desc = ServiceDescriptor.create(
            "axion-gate",
            [ep_backup, ep_b, ep_a],
            namespace="core",
            ttl_seconds=30,
            issued_tick=100,
        )
        resolver = DeterministicResolver()
        resolver.register(desc)

        r1 = resolver.resolve("axion-gate", namespace="core", now_tick=110)
        r2 = resolver.resolve(desc.service_id, now_tick=110)
        self.assertTrue(r1["ok"] and r2["ok"])
        self.assertEqual(r1["selected"]["host"], "10.0.0.1")
        self.assertEqual(r2["selected"]["host"], "10.0.0.1")
        self.assertEqual(r1["service_id"], desc.service_id)
        self.assertTrue(r1["trace_sha3_512"].startswith("sha3-512:"))

        # Identical replay produces identical trace digest
        r1_replay = resolver.resolve("axion-gate", namespace="core", now_tick=110)
        self.assertEqual(r1["trace_sha3_512"], r1_replay["trace_sha3_512"])

    def test_fail_closed_on_tamper_expiry_and_unknown(self) -> None:
        desc = ServiceDescriptor.create(
            "receipt-ledger",
            [ServiceEndpoint("127.0.0.1", 9000, "tcp")],
            ttl_seconds=10,
            issued_tick=5,
        )
        tampered = desc.to_dict()
        tampered["endpoints"][0]["port"] = 9999
        with self.assertRaises(ValueError):
            ServiceDescriptor.from_dict(tampered)

        resolver = DeterministicResolver()
        resolver.register(desc)

        expired = resolver.resolve("receipt-ledger", now_tick=16)
        self.assertFalse(expired["ok"])
        self.assertEqual(expired["trit"], -1)
        self.assertEqual(expired["code"], "ERR_DESCRIPTOR_EXPIRED")

        missing = resolver.resolve("nonexistent", now_tick=10)
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["trit"], -1)
        self.assertEqual(missing["code"], "ERR_SERVICE_NOT_FOUND")


if __name__ == "__main__":
    unittest.main()
