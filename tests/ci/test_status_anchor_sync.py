"""Unit tests for scripts/ci/check_status_anchor_sync.py."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "ci"))

import check_status_anchor_sync as checker  # noqa: E402


class TestStatusAnchorSync(unittest.TestCase):
    def test_current_repo_passes(self) -> None:
        if not (ROOT / "pyproject.toml").is_file():
            self.skipTest("minimal checkout without pyproject.toml")
        errors = checker.check_repo(ROOT)
        self.assertEqual(errors, [])

    def test_detects_version_mismatch_and_stale_phrase(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs" / "governance").mkdir(parents=True)
            (root / "pyproject.toml").write_text(
                '[project]\nname = "t81"\nversion = "2.4.0"\n', encoding="utf-8"
            )
            (root / "docs" / "governance" / "PUBLIC_API_LOCK.json").write_text(
                json.dumps({"version": "2.3.1"}), encoding="utf-8"
            )
            (root / "AGENTS.md").write_text(
                "Python SDK t81==2.3.1; PyPI still serves `t81==2.3.0`.\n",
                encoding="utf-8",
            )
            (root / "docs" / "ROADMAP.md").write_text(
                "Updated roadmap for 2.3.1.\n", encoding="utf-8"
            )

            errors = checker.check_repo(root)
            self.assertTrue(any("version mismatch" in e for e in errors), errors)
            self.assertTrue(any("stale status phrase" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
