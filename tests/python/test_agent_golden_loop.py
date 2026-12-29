"""Live test for the external-consumer golden agent loop."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
SDK_PYTHON = REPO_ROOT / "sdk" / "python"
if str(SDK_PYTHON) not in sys.path:
    sys.path.insert(0, str(SDK_PYTHON))

LOOP_PATH = REPO_ROOT / "examples" / "external-consumer-template" / "agent_golden_loop.py"
T81_BIN = Path(os.environ.get("T81_BIN", str(REPO_ROOT / "build" / "t81")))
_SPEC = importlib.util.spec_from_file_location("agent_golden_loop", LOOP_PATH)
assert _SPEC is not None and _SPEC.loader is not None
loop = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(loop)


class AgentGoldenLoopTest(unittest.TestCase):
    def test_golden_loop_with_live_mcp(self) -> None:
        env = dict(os.environ, PYTHONPATH=str(SDK_PYTHON), T81_BIN=str(T81_BIN))
        result = subprocess.run(
            [sys.executable, "-B", str(LOOP_PATH)], env=env, capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, (result.stdout, result.stderr))
        report = json.loads(result.stdout)
        self.assertTrue(report["ok"])
        self.assertEqual(report["steps"]["tool_count"], 17)
        self.assertEqual(report["steps"]["commit"]["trit"], 1)
        self.assertEqual(report["steps"]["receipt"], {"trit": 1, "ed25519_verified": True})

    def test_receipt_check_rejects_missing_or_unverified_receipts(self) -> None:
        commit = {"receipt_canonfs_ref": "a" * 64, "tx_id": "tx-1"}
        good = {
            "receipt_canonfs_ref": "a" * 64,
            "tx_id": "tx-1",
            "agent_id": loop.AGENT_ID,
            "trit": 1,
            "ed25519_verified": True,
        }
        base = {"schema": "t81.receipt-inspect.v1", "ok": True}
        self.assertEqual(loop.check_receipt({**base, "receipts": [good]}, commit), good)
        for inspect in (
            {"error": "unavailable"},
            {**base, "receipts": []},
            {**base, "receipts": [{**good, "ed25519_verified": False}]},
            {**base, "receipts": [{**good, "tx_id": "tx-2"}]},
            {**base, "receipts": [{**good, "trit": 0}]},
        ):
            with self.subTest(inspect=inspect), self.assertRaises(RuntimeError):
                loop.check_receipt(inspect, commit)


if __name__ == "__main__":
    unittest.main()
