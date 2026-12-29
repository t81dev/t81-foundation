"""Invariant checks for the ARCH-003 external evidence watch ledger."""

from __future__ import annotations

import json
from pathlib import Path
import unittest
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[2]
LEDGER = ROOT / "docs" / "research" / "continuity" / "evidence" / "arch003_external_watch.json"
RECORD = ROOT / "docs" / "research" / "continuity" / "ARCH003_EXTERNAL_EVIDENCE_WATCH.md"

ALLOWED_GRADES = {
    "upstream_release",
    "partially_applied_patch_series",
    "active_patch_development",
    "rfc",
    "test_report",
}
ALLOWED_VERIFICATION = {"verified", "verified_with_correction", "unverified", "fetch_failed"}


def _iter_urls(entry: dict) -> list[str]:
    urls = list(entry.get("clock_semantics_reference", []))
    for dev in entry["developments"]:
        urls.extend(dev["sources"])
    urls.extend(ev.get("source", "") for ev in entry["host_suspend_gap"]["qualifying_evidence"])
    return [u for u in urls if u]


class Arch003ExternalWatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ledger = json.loads(LEDGER.read_text(encoding="utf-8"))

    def test_record_and_schema_present(self) -> None:
        self.assertTrue(RECORD.is_file())
        self.assertEqual(self.ledger["schema"], "t81.continuity.arch003-external-watch.v1")
        self.assertEqual(self.ledger["record_status"], "observation_only")
        self.assertTrue(self.ledger["entries"])

    def test_authorization_flags_unchanged(self) -> None:
        auth = self.ledger["authorization"]
        self.assertFalse(auth["arch003_authorization_changed"])
        self.assertFalse(auth["protocol_changes_authorized"])
        self.assertFalse(auth["experiments_authorized"])
        self.assertEqual(auth["canonical_hypothesis"], "H05")
        self.assertEqual(auth["blocking_qualification"], "HOST_CLOCK_ENFORCEMENT_BLOCKED")
        for rel in auth["governing_proposals"]:
            self.assertTrue((ROOT / rel).is_file(), rel)

    def test_gap_resolution_requires_qualifying_evidence(self) -> None:
        for entry in self.ledger["entries"]:
            gap = entry["host_suspend_gap"]
            if gap["status"] != "unresolved":
                self.assertTrue(gap["qualifying_evidence"], entry["window_end"])
                for ev in gap["qualifying_evidence"]:
                    for key in ("source", "guest_arch", "host_sleep_method", "revisions"):
                        self.assertTrue(ev.get(key), f"{entry['window_end']}: missing {key}")
                    self.assertEqual(ev["guest_arch"], "aarch64")

    def test_developments_do_not_claim_gap_closure_alone(self) -> None:
        for entry in self.ledger["entries"]:
            closes = any(dev["closes_host_suspend_gap"] for dev in entry["developments"])
            if closes:
                self.assertNotEqual(entry["host_suspend_gap"]["status"], "unresolved")
                self.assertTrue(entry["host_suspend_gap"]["qualifying_evidence"])

    def test_development_fields(self) -> None:
        for entry in self.ledger["entries"]:
            ids = [dev["id"] for dev in entry["developments"]]
            self.assertEqual(len(ids), len(set(ids)))
            for dev in entry["developments"]:
                self.assertIn(dev["evidence_grade"], ALLOWED_GRADES, dev["id"])
                self.assertIn(dev["session_verification"], ALLOWED_VERIFICATION, dev["id"])
                self.assertTrue(dev["sources"], dev["id"])
                self.assertTrue(dev["session_verification_note"], dev["id"])

    def test_source_urls_have_no_tracking_parameters(self) -> None:
        for entry in self.ledger["entries"]:
            for url in _iter_urls(entry):
                parsed = urlparse(url)
                self.assertEqual(parsed.scheme, "https", url)
                params = parse_qs(parsed.query)
                self.assertFalse(
                    [k for k in params if k.startswith("utm_")], f"tracking parameter in {url}"
                )


    def test_windows_sparse_checkout_includes_required_files(self) -> None:
        workflow = ROOT / ".github" / "workflows" / "ci.yml"
        if not workflow.is_file():
            self.skipTest("checkout without workflow files")
        text = workflow.read_text(encoding="utf-8")
        required = [LEDGER.relative_to(ROOT).as_posix(), RECORD.relative_to(ROOT).as_posix()]
        required += self.ledger["authorization"]["governing_proposals"]
        for rel in required:
            self.assertIn(f"/{rel}\n", text)


if __name__ == "__main__":
    unittest.main()
