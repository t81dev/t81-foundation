#!/usr/bin/env python3
"""Runnable Second-Frontier (cost-to-outcome) substitution demo.

Demonstrates the trace-to-local flywheel using T81's deterministic
{-1, 0, +1} Stigler router and ``compare_providers`` sovereignty test:
  1. Baseline: frontier model handles every claim unconditionally.
  2. Candidate: sub-millisecond deterministic decision engine handles routine
     claims (+1) and escalates only uncertain (trit=0) claims to local/frontier.
  3. Emits a canonical ``t81.eval-compare.v1`` JSON report with SHA3-512 digest.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sdk" / "python"))

from t81.eval_compare import CostOutcomeRecord, DifficultyRouter, compare_providers  # noqa: E402


def main() -> int:
    router = DifficultyRouter(
        action_ceilings={"trade_claim": "frontier"},
        default_ceiling="local-small",
    )

    # Synthetic matched claims corpus (verdict +1 = verified payout decision).
    claims = [
        ("claim-001", 1),   # routine -> deterministic resolves at +1
        ("claim-002", 1),   # routine -> deterministic resolves at +1
        ("claim-003", 1),   # routine -> deterministic resolves at +1
        ("claim-004", 0),   # borderline -> trit=0 triggers Stigler escalation
        ("claim-005", 1),   # routine -> deterministic resolves at +1
    ]

    baseline = [
        CostOutcomeRecord(
            task_id=cid,
            provider_id="frontier-cloud",
            model_id="frontier-llm-v1",
            effort_tier="frontier",
            outcome_verdict=1,
            latency_ms=850.0,
            estimated_cost_usd=0.042,
            tokens_in=1400,
            tokens_out=250,
        )
        for cid, _ in claims
    ]

    candidate = []
    for cid, front_door_trit in claims:
        decision = router.route("trade_claim", front_door_trit, current_tier="deterministic")
        if decision.selected_tier == "deterministic":
            candidate.append(
                CostOutcomeRecord(
                    task_id=cid,
                    provider_id="t81-axion-decision",
                    model_id="route-fixed-v1",
                    effort_tier="deterministic",
                    outcome_verdict=1,
                    latency_ms=0.30,
                    estimated_cost_usd=0.0,
                )
            )
        else:
            # Escalated borderline claim handled by local-small open-weight model
            candidate.append(
                CostOutcomeRecord(
                    task_id=cid,
                    provider_id="t81-local-sbdr",
                    model_id="bitnet-2b-sbdr",
                    effort_tier=decision.selected_tier or "local-small",
                    outcome_verdict=1,
                    latency_ms=42.0,
                    estimated_cost_usd=0.0004,
                    tokens_in=1400,
                    tokens_out=250,
                )
            )

    report = compare_providers(baseline, candidate)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["decision"]["verdict_trit"] == 1 else 1


if __name__ == "__main__":
    raise SystemExit(main())
