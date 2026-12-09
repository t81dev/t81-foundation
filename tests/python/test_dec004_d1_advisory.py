"""Unit & integration tests for the bounded DEC-004 D1 Plane 2 advisory prototype."""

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

PROTO_PATH = (
    REPO_ROOT
    / "examples"
    / "research"
    / "dec004-d1-advisory-prototype"
    / "d1_regime_advisor.py"
)
_SPEC = importlib.util.spec_from_file_location("d1_regime_advisor", PROTO_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
sys.modules["d1_regime_advisor"] = _MOD
_SPEC.loader.exec_module(_MOD)


class TestDec004D1AdvisoryPrototype(unittest.TestCase):
    def test_compact_linear_advisor_scoring(self) -> None:
        advisor = _MOD.CompactLinearAdvisor(min_confidence=0.65)
        safe = _MOD.EditCandidate("src/app.py", 128, True, "x = 1\n")
        risky = _MOD.EditCandidate("src/huge.py", 16384, False, "x = 2\n")
        self.assertGreaterEqual(advisor.score_confidence(safe), 0.65)
        self.assertLess(advisor.score_confidence(risky), 0.65)
        self.assertIsNotNone(advisor.propose(safe, Path("src/app.py"), {"trit": 1}))
        self.assertIsNone(advisor.propose(risky, Path("src/huge.py"), {"trit": 1}))

    def test_d1_end_to_end_with_live_mcp(self) -> None:
        t81_bin = Path(os.environ.get("T81_BIN", str(REPO_ROOT / "build" / "t81")))
        if not t81_bin.exists():
            self.skipTest(f"t81 binary not built at {t81_bin}")

        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            pol = ws / "axion_root.apl"
            pol.write_text(
                '(policy\n  (require-axion-event (reason "allow-path:src/**"))\n)\n',
                encoding="utf-8",
            )
            report = _MOD.run_d1_comparison(ws, pol, t81_binary=t81_bin)
            by_id = {d["task_id"]: d for d in report["details"]}

            # 1. High-confidence allowed edit commits via advisor without fallback
            t1 = by_id["t1_safe_src_with_test"]
            self.assertTrue(t1["model_invoked"])
            self.assertFalse(t1["used_fallback"])
            self.assertEqual(t1["trit"], 1)
            self.assertEqual((ws / "src" / "module.py").read_text(encoding="utf-8"), "VALUE = 2\n")

            # 2. Low-confidence edit yields to deterministic fallback
            t2 = by_id["t2_low_conf_large_delta"]
            self.assertTrue(t2["model_invoked"])
            self.assertTrue(t2["used_fallback"])
            self.assertEqual(t2["trit"], 1)
            self.assertEqual(
                (ws / "src" / "bulk.py").read_text(encoding="utf-8"),
                "# deterministic safe patch\n",
            )

            # 3. Immutable policy root short-circuits before advisor invocation
            t3 = by_id["t3_immutable_policy_root"]
            self.assertFalse(t3["model_invoked"])
            self.assertFalse(t3["used_fallback"])
            self.assertEqual(t3["trit"], -1)

            # 4. eval_compare verdict is deterministic and non-regressing
            comp = report["comparison"]
            self.assertEqual(comp["schema"], "t81.eval-compare.v1")
            self.assertEqual(comp["baseline"]["pass_rate"], 1.0)
            self.assertEqual(comp["candidate"]["pass_rate"], 1.0)
            self.assertEqual(comp["decision"]["verdict_trit"], 1)
            self.assertTrue(comp["report_sha3_512"].startswith("sha3-512:"))


if __name__ == "__main__":
    unittest.main()
