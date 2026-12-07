"""Unit tests for t81.eval_compare (Second-Frontier cost-to-outcome primitives)."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sdk" / "python"))

from t81.eval_compare import (  # noqa: E402
    CostOutcomeRecord,
    DifficultyRouter,
    SCHEMA_EVAL_COMPARE_V1,
    compare_providers,
)


def _rec(
    task_id: str,
    provider: str,
    model: str,
    tier: str,
    verdict: int,
    latency_ms: float,
    cost_usd: float,
    tokens: int = 0,
) -> CostOutcomeRecord:
    return CostOutcomeRecord(
        task_id=task_id,
        provider_id=provider,
        model_id=model,
        effort_tier=tier,
        outcome_verdict=verdict,
        latency_ms=latency_ms,
        estimated_cost_usd=cost_usd,
        tokens_in=tokens,
        tokens_out=tokens // 2,
    )


class TestDifficultyRouter(unittest.TestCase):
    def test_least_intelligence_policy_and_stigler_escalation(self) -> None:
        router = DifficultyRouter(
            action_ceilings={
                "routine_triage": "local-small",
                "high_stakes_claim": "frontier",
                "strict_schema_gate": "deterministic",
            },
            default_ceiling="local-small",
        )

        # -1 fails closed before any model spend
        d_deny = router.route("high_stakes_claim", -1, current_tier="deterministic")
        self.assertEqual(d_deny.verdict_trit, -1)
        self.assertIsNone(d_deny.selected_tier)
        self.assertFalse(d_deny.escalated)

        # +1 stays at current deterministic tier
        d_ok = router.route("routine_triage", 1, current_tier="deterministic")
        self.assertEqual(d_ok.verdict_trit, 1)
        self.assertEqual(d_ok.selected_tier, "deterministic")
        self.assertFalse(d_ok.escalated)

        # 0 escalates one step within ceiling (deterministic -> local-small)
        d_esc = router.route("routine_triage", 0, current_tier="deterministic")
        self.assertEqual(d_esc.verdict_trit, 0)
        self.assertEqual(d_esc.selected_tier, "local-small")
        self.assertTrue(d_esc.escalated)
        self.assertFalse(d_esc.quarantined)

        # 0 at policy ceiling quarantines instead of escalating to frontier
        d_quar = router.route("routine_triage", 0, current_tier="local-small")
        self.assertEqual(d_quar.verdict_trit, 0)
        self.assertIsNone(d_quar.selected_tier)
        self.assertFalse(d_quar.escalated)
        self.assertTrue(d_quar.quarantined)

        # Direct frontier call on routine_triage is denied by least-intelligence ceiling
        d_cap = router.route("routine_triage", 1, current_tier="frontier")
        self.assertEqual(d_cap.verdict_trit, -1)
        self.assertIn("tier_exceeds_policy_ceiling", d_cap.reason)

        # High-stakes action may escalate from local-small -> frontier on trit=0
        d_hi = router.route("high_stakes_claim", 0, current_tier="local-small")
        self.assertEqual(d_hi.selected_tier, "frontier")
        self.assertTrue(d_hi.escalated)


class TestCompareProviders(unittest.TestCase):
    def test_pareto_promotion_and_deterministic_digest(self) -> None:
        baseline = [
            _rec("t1", "frontier-api", "frontier-xl", "frontier", 1, 820.0, 0.040, 1200),
            _rec("t2", "frontier-api", "frontier-xl", "frontier", 1, 910.0, 0.045, 1300),
            _rec("t3", "frontier-api", "frontier-xl", "frontier", 0, 780.0, 0.038, 1100),
        ]
        candidate = [
            _rec("t3", "t81-local", "bitnet-2b-sbdr", "local-small", 0, 42.0, 0.0005, 1100),
            _rec("t1", "t81-local", "bitnet-2b-sbdr", "local-small", 1, 38.0, 0.0004, 1200),
            _rec("t2", "t81-local", "bitnet-2b-sbdr", "local-small", 1, 45.0, 0.0005, 1300),
        ]

        r1 = compare_providers(baseline, candidate)
        r2 = compare_providers(list(reversed(baseline)), list(reversed(candidate)))

        self.assertEqual(r1["schema"], SCHEMA_EVAL_COMPARE_V1)
        self.assertEqual(r1["decision"]["verdict_trit"], 1)
        self.assertEqual(r1["decision"]["verdict"], "promote")
        self.assertEqual(r1["report_sha3_512"], r2["report_sha3_512"])
        self.assertTrue(r1["report_sha3_512"].startswith("sha3-512:"))
        self.assertLess(r1["deltas"]["cost_ratio"], 0.02)

    def test_outcome_regression_rejected(self) -> None:
        baseline = [
            _rec("t1", "frontier-api", "frontier-xl", "frontier", 1, 800.0, 0.04),
            _rec("t2", "frontier-api", "frontier-xl", "frontier", 1, 810.0, 0.04),
        ]
        candidate = [
            _rec("t1", "t81-local", "tiny-fast", "local-small", 1, 10.0, 0.0001),
            _rec("t2", "t81-local", "tiny-fast", "local-small", -1, 10.0, 0.0001),
        ]
        report = compare_providers(baseline, candidate)
        self.assertEqual(report["decision"]["verdict_trit"], -1)
        self.assertEqual(report["decision"]["verdict"], "reject")

    def test_tradeoff_quarantined_for_review(self) -> None:
        baseline = [
            _rec("t1", "local", "small-v1", "local-small", 0, 20.0, 0.001),
            _rec("t2", "local", "small-v1", "local-small", 1, 20.0, 0.001),
        ]
        candidate = [
            _rec("t1", "frontier", "xl-v2", "frontier", 1, 500.0, 0.05),
            _rec("t2", "frontier", "xl-v2", "frontier", 1, 500.0, 0.05),
        ]
        report = compare_providers(baseline, candidate)
        self.assertEqual(report["decision"]["verdict_trit"], 0)
        self.assertEqual(report["decision"]["verdict"], "quarantine")

    def test_mismatched_tasks_and_invalid_inputs_fail_closed(self) -> None:
        b = [_rec("t1", "p", "m", "deterministic", 1, 1.0, 0.0)]
        c = [_rec("t2", "p", "m", "deterministic", 1, 1.0, 0.0)]
        with self.assertRaises(ValueError):
            compare_providers(b, c)
        with self.assertRaises(ValueError):
            CostOutcomeRecord("t1", "p", "m", "bogus-tier", 1, 1.0)
        with self.assertRaises(ValueError):
            CostOutcomeRecord("t1", "p", "m", "deterministic", 2, 1.0)
        with self.assertRaises(ValueError):
            CostOutcomeRecord("t1", "p", "m", "deterministic", 1, -0.1)


if __name__ == "__main__":
    unittest.main()
