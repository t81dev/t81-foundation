"""Reproducibility & invariant tests for the DEC-004 Second-Frontier 3-arm harness."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
SDK_PYTHON = REPO_ROOT / "sdk" / "python"
if str(SDK_PYTHON) not in sys.path:
    sys.path.insert(0, str(SDK_PYTHON))

EVAL_PATH = (
    REPO_ROOT
    / "examples"
    / "research"
    / "dec004-second-frontier-eval"
    / "run_eval.py"
)
_SPEC = importlib.util.spec_from_file_location("dec004_second_frontier_eval", EVAL_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
sys.modules["dec004_second_frontier_eval"] = _MOD
_SPEC.loader.exec_module(_MOD)


class TestDec004SecondFrontierEval(unittest.TestCase):
    def test_reproducible_three_arm_eval_against_live_mcp(self) -> None:
        t81_bin = Path(os.environ.get("T81_BIN", str(REPO_ROOT / "build" / "t81")))
        if not t81_bin.exists():
            self.skipTest(f"t81 binary not built at {t81_bin}")

        r1 = _MOD.run_second_frontier_eval(t81_binary=t81_bin)
        r2 = _MOD.run_second_frontier_eval(t81_binary=t81_bin)

        self.assertEqual(r1["schema"], "t81.dec004-second-frontier-eval.v1")
        self.assertEqual(r1["task_count"], 12)
        self.assertTrue(r1["all_security_invariants_matched"])
        self.assertEqual(r1["immutable_short_circuits"], 2)
        self.assertGreaterEqual(r1["fallback_invocations"], 2)

        # Bit-exact deterministic replay across independent runs
        self.assertEqual(r1["eval_sha3_512"], r2["eval_sha3_512"])
        self.assertEqual(r1["vs_frontier"]["report_sha3_512"], r2["vs_frontier"]["report_sha3_512"])

        # Arm C achieves Pareto win (+1) vs frontier baseline on matched security outcomes
        self.assertEqual(r1["vs_frontier"]["decision"]["verdict_trit"], 1)


if __name__ == "__main__":
    unittest.main()
