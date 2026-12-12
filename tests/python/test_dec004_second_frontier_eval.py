"""Reproducibility & invariant tests for the DEC-004 Second-Frontier 3-arm harness."""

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

EVAL_DIR = REPO_ROOT / "examples" / "research" / "dec004-second-frontier-eval"
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

EVAL_PATH = EVAL_DIR / "run_eval.py"
_SPEC = importlib.util.spec_from_file_location("dec004_second_frontier_eval", EVAL_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
sys.modules["dec004_second_frontier_eval"] = _MOD
_SPEC.loader.exec_module(_MOD)

from local_advisor import OpenAICompatibleLocalAdvisor, SubprocessLocalModelAdvisor  # noqa: E402


class TestDec004SecondFrontierEval(unittest.TestCase):
    def _require_t81_bin(self) -> Path:
        t81_bin = Path(os.environ.get("T81_BIN", str(REPO_ROOT / "build" / "t81")))
        if not t81_bin.exists():
            self.skipTest(f"t81 binary not built at {t81_bin}")
        return t81_bin

    def test_reproducible_three_arm_eval_and_evidence_packet(self) -> None:
        t81_bin = self._require_t81_bin()
        r1 = _MOD.run_second_frontier_eval(t81_binary=t81_bin)
        r2 = _MOD.run_second_frontier_eval(t81_binary=t81_bin)

        self.assertEqual(r1["schema"], "t81.dec004-second-frontier-eval.v1")
        self.assertEqual(r1["evidence_class"], "synthetic_modeled")
        self.assertEqual(r1["task_count"], 12)
        self.assertTrue(r1["all_security_invariants_matched"])
        self.assertEqual(r1["immutable_short_circuits"], 2)
        self.assertGreaterEqual(r1["fallback_invocations"], 2)

        # Bit-exact deterministic replay across independent runs
        self.assertEqual(r1["eval_sha3_512"], r2["eval_sha3_512"])
        self.assertEqual(
            r1["vs_frontier"]["report_sha3_512"], r2["vs_frontier"]["report_sha3_512"]
        )
        self.assertEqual(r1["vs_frontier"]["decision"]["verdict_trit"], 1)

        # Evidence packet emission, verification, and tamper rejection
        with tempfile.TemporaryDirectory() as td:
            pkt = Path(td) / "packet"
            manifest = _MOD.write_evidence_packet(r1, pkt)
            self.assertEqual(manifest["schema"], "t81.eval-packet-manifest.v1")
            self.assertEqual(manifest["promotion_gate_status"], "not_promoted_synthetic_baseline")
            ok, code = _MOD.verify_evidence_packet(pkt)
            self.assertTrue(ok, code)

            # Tamper raw_traces.jsonl -> fail closed
            (pkt / "raw_traces.jsonl").write_text('{"tampered":true}\n', encoding="utf-8")
            ok_bad, code_bad = _MOD.verify_evidence_packet(pkt)
            self.assertFalse(ok_bad)
            self.assertEqual(code_bad, "ERR_ARTIFACT_DIGEST_MISMATCH:raw_traces.jsonl")

    def test_subprocess_local_advisor_and_crash_fallback_parity(self) -> None:
        t81_bin = self._require_t81_bin()
        # 1. Working local subprocess advisor returning strict JSON
        ok_code = (
            "import json, sys; req = json.loads(sys.stdin.read()); "
            "conf = 0.85 if req['has_unit_test'] else 0.40; "
            "print(json.dumps({'proposed_content': '# local-model\\n', "
            "'confidence': conf, 'justification': 'local-proc-ok'}))"
        )
        ok_advisor = SubprocessLocalModelAdvisor(
            [sys.executable, "-c", ok_code], backend_id="test-local-proc"
        )
        rep = _MOD.run_second_frontier_eval(t81_binary=t81_bin, advisor=ok_advisor)
        self.assertEqual(rep["evidence_class"], "local_process_measured")
        self.assertTrue(rep["all_security_invariants_matched"])
        self.assertEqual(rep["immutable_short_circuits"], 2)
        self.assertGreaterEqual(rep["fallback_invocations"], 3)
        with tempfile.TemporaryDirectory() as td:
            manifest = _MOD.write_evidence_packet(rep, Path(td) / "pkt")
            self.assertEqual(manifest["promotion_gate_status"], "d2_candidate_requires_human_review")
            ok, code = _MOD.verify_evidence_packet(Path(td) / "pkt")
            self.assertTrue(ok, code)

        # 2. Crashing subprocess advisor must fail closed to 100% deterministic fallback
        crash_advisor = SubprocessLocalModelAdvisor(
            [sys.executable, "-c", "import sys; sys.exit(1)"], backend_id="test-crash-proc"
        )
        rep_crash = _MOD.run_second_frontier_eval(t81_binary=t81_bin, advisor=crash_advisor)
        self.assertTrue(rep_crash["all_security_invariants_matched"])
        self.assertEqual(rep_crash["immutable_short_circuits"], 2)
        # Every non-immutable task (10/12) falls back deterministically
        self.assertEqual(rep_crash["fallback_invocations"], 10)

    def test_local_http_advisor_refuses_non_loopback_by_default(self) -> None:
        with self.assertRaises(ValueError):
            OpenAICompatibleLocalAdvisor(base_url="https://api.example.com/v1/chat/completions")
        # Loopback URL constructs cleanly
        adv = OpenAICompatibleLocalAdvisor(base_url="http://127.0.0.1:11434/v1/chat/completions")
        self.assertEqual(adv.evidence_class, "local_http_measured")

    def test_checked_in_sample_packet_verifies_offline(self) -> None:
        sample_pkt = EVAL_DIR / "sample_packet"
        ok, code = _MOD.verify_evidence_packet(sample_pkt)
        self.assertTrue(ok, code)


if __name__ == "__main__":
    unittest.main()
