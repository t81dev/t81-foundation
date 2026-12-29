"""Unit tests for scripts/ci/check_ai_status_doc_freshness.py."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "ci" / "check_ai_status_doc_freshness.py"


class TestAiStatusDocFreshness(unittest.TestCase):
    def _run(self, required: list[str], *extra: str) -> tuple[int, dict]:
        with tempfile.TemporaryDirectory() as tmp:
            expectations = Path(tmp) / "expectations.json"
            expectations.write_text(
                json.dumps(
                    {
                        "schema": "t81.ai.status-doc-freshness-expectations.v1",
                        "default_max_age_days": 30,
                        "default_warn_age_days": 21,
                        "documents": [
                            {
                                "path": "docs/status/CI_WORKFLOW_CONFIRMATION.md",
                                "required_substrings": required,
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            out = Path(tmp) / "report.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--expectations-file",
                    str(expectations),
                    "--as-of-date",
                    "2999-01-01",
                    "--out-json",
                    str(out),
                    *extra,
                ],
                capture_output=True,
                text=True,
            )
            return proc.returncode, json.loads(out.read_text(encoding="utf-8"))

    def test_stale_document_fails_by_default(self) -> None:
        code, report = self._run([])
        self.assertEqual(code, 1)
        self.assertEqual(report["documents"][0]["status"], "fail")

    def test_advisory_age_reports_stale_document(self) -> None:
        code, report = self._run([], "--advisory-age")
        self.assertEqual(code, 0)
        self.assertEqual(report["documents"][0]["status"], "stale")
        self.assertEqual(len(report["warnings"]), 1)

    def test_advisory_age_keeps_structural_failures(self) -> None:
        code, report = self._run(["## missing heading for this test"], "--advisory-age")
        self.assertEqual(code, 1)
        self.assertEqual(report["documents"][0]["status"], "fail")


if __name__ == "__main__":
    unittest.main()
