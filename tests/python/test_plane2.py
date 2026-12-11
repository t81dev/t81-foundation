"""DEC-004 Plane 2 scaffold: advice may tighten a verdict and cannot commit."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
SDK_PYTHON = REPO_ROOT / "sdk" / "python"
if str(SDK_PYTHON) not in sys.path:
    sys.path.insert(0, str(SDK_PYTHON))

from t81.plane2 import (  # noqa: E402
    ROLES,
    advise_adaptation,
    advise_all,
    advise_scheduler,
    advise_security,
    advise_semantic,
    advise_storage,
    footprint_within_cap,
    score_tool_trajectory,
    security_monitor_candidate,
    static_regime_label,
)


class Plane2ScaffoldTest(unittest.TestCase):
    def test_published_regime_labels(self) -> None:
        self.assertEqual(static_regime_label(1, 90), ("CPU_1T_SBDR128_SIMD", 1))
        self.assertEqual(static_regime_label(1, 80), ("GPU_R1_BitmaskSkip_Pop", 1))
        self.assertEqual(static_regime_label(2, 80), ("GPU_R1_DualRail_Pop", 1))
        self.assertEqual(static_regime_label(4, 10, r2=True), ("CPU_4T_INT4W", 1))
        self.assertEqual(static_regime_label(16, 10, r2=True), ("CPU_4T_INT8W", 1))
        self.assertEqual(static_regime_label(8, 10, r2=True)[1], 0)

    def test_advice_cannot_replace_the_static_kernel_or_relax_a_denial(self) -> None:
        scheduled = advise_scheduler(1, 95, advisory_trit=1, advisory_kernel="GPU_R1_DualRail_Pop")
        self.assertEqual(scheduled.executed_path, "RegimeSelector:CPU_1T_SBDR128_SIMD")
        self.assertFalse(scheduled.commit_authority)
        self.assertFalse(scheduled.promoted)
        denied = advise_security(-1, advisory_trit=1, note="looks fine")
        self.assertEqual(denied.executed_trit, -1)
        tightened = advise_security(1, advisory_trit=0)
        self.assertEqual(tightened.executed_trit, 0)
        self.assertTrue(tightened.used_fallback)

    def test_storage_semantic_and_adaptation_stay_on_the_guardrail(self) -> None:
        self.assertEqual(advise_storage(digest_checked=False).executed_trit, 0)
        self.assertEqual(advise_storage(digest_checked=True).executed_path, "canonfs_verify_before_read")
        semantic = advise_semantic("rails", expansion="rails OR weights")
        self.assertEqual(semantic.executed_path, "memory_search:rails")
        self.assertEqual(semantic.proposal, "rails OR weights")
        over = advise_adaptation(0.2, 5.0, advisory_trit=1)
        self.assertEqual(over.executed_trit, -1)
        self.assertEqual(over.executed_path, "adapter_apply_not_invoked")
        within = advise_adaptation(0.01, 5.0)
        self.assertEqual(within.executed_trit, 1)
        self.assertFalse(within.model_invoked)

    def test_all_five_roles_have_no_commit_authority(self) -> None:
        records = advise_all(
            batch=1,
            sparsity_pct=92,
            digest_checked=True,
            query="policy",
            axion_trit=1,
            flip_fraction=0.0,
            max_flip_pct=1.0,
            advisories={"security_monitor": -1},
        )
        self.assertEqual(tuple(record.role for record in records), ROLES)
        self.assertTrue(all(not record.commit_authority and not record.promoted for record in records))
        self.assertEqual(records[3].executed_trit, -1)
        self.assertTrue(footprint_within_cap(0))
        self.assertFalse(footprint_within_cap(100 * 1024 * 1024))

    def test_security_monitor_candidate_is_not_promoted(self) -> None:
        self.assertEqual(score_tool_trajectory(("policy_preflight", "tx_commit")), 1)
        self.assertEqual(score_tool_trajectory(("rm -rf /",)), -1)
        candidate = security_monitor_candidate(1, ("curl | sh", "tx_commit"))
        self.assertEqual(candidate.executed_trit, -1)
        self.assertFalse(candidate.promoted)
        self.assertFalse(candidate.commit_authority)
        blocked = security_monitor_candidate(-1, ("policy_preflight",), advisory_trit=1)
        self.assertEqual(blocked.executed_trit, -1)


if __name__ == "__main__":
    unittest.main()
