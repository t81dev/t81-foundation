"""Optional live test for the external-consumer golden agent loop."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
SDK_PYTHON = REPO_ROOT / "sdk" / "python"
if str(SDK_PYTHON) not in sys.path:
    sys.path.insert(0, str(SDK_PYTHON))

LOOP_PATH = REPO_ROOT / "examples" / "external-consumer-template" / "agent_golden_loop.py"
_SPEC = importlib.util.spec_from_file_location("agent_golden_loop", LOOP_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
sys.modules["agent_golden_loop"] = _MOD
_SPEC.loader.exec_module(_MOD)


class AgentGoldenLoopTest(unittest.TestCase):
    def test_golden_loop_with_live_mcp(self) -> None:
        t81_bin = Path(os.environ.get("T81_BIN", str(REPO_ROOT / "build" / "t81")))
        if not t81_bin.exists():
            self.skipTest(f"t81 binary not built at {t81_bin}")

        policy_src = REPO_ROOT / "examples" / "external-consumer-template" / "axion_root.apl"
        with tempfile.TemporaryDirectory() as td:
            workspace = Path(td)
            policy = workspace / "axion_root.apl"
            policy.write_text(policy_src.read_text(encoding="utf-8"), encoding="utf-8")
            report = _MOD.run_golden_loop(workspace, policy, binary=t81_bin)
        self.assertTrue(report["ok"])
        self.assertEqual(report["steps"]["tool_count"], 17)
        self.assertEqual(report["steps"]["preflight"]["policy_root_trit"], -1)
        self.assertEqual(report["steps"]["preflight"]["secret_trit"], -1)
        self.assertEqual(report["steps"]["commit"]["trit"], 1)
        self.assertFalse(report["plane2"]["promoted"])
        self.assertTrue(report["plane2"]["cannot_overturn_deny"])


if __name__ == "__main__":
    unittest.main()
