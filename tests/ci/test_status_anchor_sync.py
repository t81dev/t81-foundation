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
            self.assertTrue(any("missing status anchor" in e for e in errors), errors)

    def test_detects_drift_in_extended_docs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs" / "governance").mkdir(parents=True)
            (root / "pyproject.toml").write_text('version = "4.0.0"\n', encoding="utf-8")
            (root / "docs" / "governance" / "PUBLIC_API_LOCK.json").write_text(
                json.dumps({"version": "4.0.0"}), encoding="utf-8"
            )
            (root / "docs" / "governance" / "SUBSTRATE_CONTRACTS.json").write_text(
                json.dumps({"substrate_version": "3.0.0"}), encoding="utf-8"
            )
            for rel in ("AGENTS.md", "docs/ROADMAP.md", *checker.VERSIONED_DOCS, *checker.SDK_DOCS):
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("t81==4.0.0\n", encoding="utf-8")
            (root / "docs" / "HANDOFF.md").write_text("v3.0.0\n", encoding="utf-8")
            (root / "sdk" / "python" / "README.md").write_text("t81==3.3.0\n", encoding="utf-8")
            (root / "CONTRIBUTING.md").write_text(
                "4.0.0 `docs/governance/PUBLIC_API_LOCK.json` `v2.3.1`\n", encoding="utf-8"
            )

            errors = checker.check_repo(root)
            self.assertEqual(len(errors), 4, errors)
            self.assertTrue(any("SUBSTRATE_CONTRACTS.json" in e for e in errors), errors)
            self.assertTrue(any(e.startswith("docs/HANDOFF.md") for e in errors), errors)
            self.assertTrue(any(e.startswith("sdk/python/README.md") for e in errors), errors)
            self.assertTrue(any("cites PUBLIC_API_LOCK.json 2.3.1" in e for e in errors), errors)

    def test_windows_sparse_checkout_includes_status_anchors(self) -> None:
        workflow = ROOT / ".github" / "workflows" / "ci.yml"
        if not workflow.is_file():
            self.skipTest("checkout without workflow files")
        text = workflow.read_text(encoding="utf-8")
        for rel in (*checker.VERSIONED_DOCS, *checker.SDK_DOCS):
            top = rel.split("/", 1)[0]
            covered = f"/{rel}\n" in text or f"/{top}/**\n" in text
            self.assertTrue(covered, f"Windows sparse checkout omits {rel}")


if __name__ == "__main__":
    unittest.main()
