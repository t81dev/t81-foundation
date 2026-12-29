"""Fail if Axion trace capture points at a missing validator or policy file."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "capture-axion-trace.sh"
VALIDATOR_RE = re.compile(
    r'python3\s+"\$REPO_ROOT/([^"]+axion_policy_validator\.py)"\s+"\$REPO_ROOT/([^"]+)"'
)


class CaptureAxionTracePathTest(unittest.TestCase):
    def test_validator_and_policy_paths_exist(self) -> None:
        text = SCRIPT.read_text(encoding="utf-8")
        match = VALIDATOR_RE.search(text)
        self.assertIsNotNone(match, "capture-axion-trace.sh must invoke the policy validator")
        validator = ROOT / match.group(1)
        policy = ROOT / match.group(2)
        self.assertTrue(validator.is_file(), f"missing validator: {validator}")
        self.assertTrue(policy.is_file(), f"missing policy: {policy}")
        self.assertNotIn("tools/axion_policy_validator.py", text)
        workflow = ROOT / ".github" / "workflows" / "ci.yml"
        if workflow.is_file():
            self.assertIn(f"/{match.group(2)}\n", workflow.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
