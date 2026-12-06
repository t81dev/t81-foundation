"""Cost-to-outcome substitution evaluator and {-1, 0, +1} Stigler difficulty router.

Implements T81's Second-Frontier (cost-to-outcome) primitives as pure,
deterministic Python utilities with zero external dependencies:

- ``CostOutcomeRecord``: canonical per-task telemetry binding provider/model,
  effort tier, latency, token/cost budget, and ternary outcome verdict
  (``-1`` fail, ``0`` quarantine/uncertain, ``+1`` verified outcome).
- ``DifficultyRouter``: enforces least-intelligence policy ceilings
  (``max_effort_tier``) and treats ``trit=0`` as the formal Stigler escalation
  trigger before invoking higher-cost/higher-capability models.
- ``compare_providers``: replays matched task outcomes across a baseline and
  candidate provider/model and emits a canonical ``t81.eval-compare.v1`` report
  with a ternary promotion verdict (``+1`` Pareto improvement / safe swap,
  ``0`` trade-off requiring review, ``-1`` regression / reject swap) and
  deterministic ``SHA3-512`` digest.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import statistics
from typing import Any, Mapping, Sequence

SCHEMA_EVAL_COMPARE_V1 = "t81.eval-compare.v1"

EFFORT_TIERS: tuple[str, ...] = ("deterministic", "local-small", "frontier")
EFFORT_TIER_RANK: dict[str, int] = {tier: idx for idx, tier in enumerate(EFFORT_TIERS)}
VALID_TRITS: frozenset[int] = frozenset((-1, 0, 1))


def _canonical_json(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _sha3_512_prefixed(text: str) -> str:
    return "sha3-512:" + hashlib.sha3_512(text.encode("utf-8")).hexdigest()


def _require_finite_nonneg(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative number")
    out = float(value)
    if not math.isfinite(out) or out < 0.0:
        raise ValueError(f"{name} must be finite and >= 0 (got {value!r})")
    return out


def _require_nonneg_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a non-negative integer (got {value!r})")
    return value


@dataclass(frozen=True)
class CostOutcomeRecord:
    """Single task execution record for cost-to-outcome evaluation."""

    task_id: str
    provider_id: str
    model_id: str
    effort_tier: str
    outcome_verdict: int
    latency_ms: float
    estimated_cost_usd: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    trace_sha3_512: str = ""
    proposed_rewrite: str | None = None
    rewritten_verdict_trit: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.task_id, str) or not self.task_id.strip():
            raise ValueError("task_id must be a non-empty string")
        if not isinstance(self.provider_id, str) or not self.provider_id.strip():
            raise ValueError("provider_id must be a non-empty string")
        if not isinstance(self.model_id, str) or not self.model_id.strip():
            raise ValueError("model_id must be a non-empty string")
        if self.effort_tier not in EFFORT_TIER_RANK:
            raise ValueError(
                f"effort_tier must be one of {EFFORT_TIERS!r} (got {self.effort_tier!r})"
            )
        if isinstance(self.outcome_verdict, bool) or self.outcome_verdict not in VALID_TRITS:
            raise ValueError(
                f"outcome_verdict must be in {{-1, 0, +1}} (got {self.outcome_verdict!r})"
            )
        if self.rewritten_verdict_trit is not None and (
            isinstance(self.rewritten_verdict_trit, bool)
            or self.rewritten_verdict_trit not in VALID_TRITS
        ):
            raise ValueError(
                f"rewritten_verdict_trit must be in {{-1, 0, +1}} "
                f"(got {self.rewritten_verdict_trit!r})"
            )
        _require_finite_nonneg(self.latency_ms, "latency_ms")
        _require_finite_nonneg(self.estimated_cost_usd, "estimated_cost_usd")
        _require_nonneg_int(self.tokens_in, "tokens_in")
        _require_nonneg_int(self.tokens_out, "tokens_out")

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "task_id": self.task_id,
            "provider_id": self.provider_id,
            "model_id": self.model_id,
            "effort_tier": self.effort_tier,
            "outcome_verdict": self.outcome_verdict,
            "latency_ms": float(self.latency_ms),
            "estimated_cost_usd": float(self.estimated_cost_usd),
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "trace_sha3_512": self.trace_sha3_512,
        }
        if self.proposed_rewrite is not None:
            out["proposed_rewrite"] = self.proposed_rewrite
        if self.rewritten_verdict_trit is not None:
            out["rewritten_verdict_trit"] = self.rewritten_verdict_trit
        return out


@dataclass(frozen=True)
class RouteDecision:
    """Result of a {-1, 0, +1} Stigler escalation routing decision."""

    verdict_trit: int
    selected_tier: str | None
    escalated: bool
    quarantined: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "verdict_trit": self.verdict_trit,
            "selected_tier": self.selected_tier,
            "escalated": self.escalated,
            "quarantined": self.quarantined,
            "reason": self.reason,
        }


class DifficultyRouter:
    """Deterministic least-intelligence router with trit=0 Stigler escalation.

    Policy binds each action class to a ``max_effort_tier`` ceiling so routine
    workflows cannot invoke over-capable frontier models without explicit
    escalation approval.
    """

    def __init__(
        self,
        action_ceilings: Mapping[str, str] | None = None,
        default_ceiling: str = "local-small",
    ) -> None:
        if default_ceiling not in EFFORT_TIER_RANK:
            raise ValueError(f"invalid default_ceiling: {default_ceiling!r}")
        self._default_ceiling = default_ceiling
        self._action_ceilings: dict[str, str] = {}
        for action, ceiling in (action_ceilings or {}).items():
            if ceiling not in EFFORT_TIER_RANK:
                raise ValueError(f"invalid ceiling {ceiling!r} for action {action!r}")
            self._action_ceilings[action] = ceiling

    def max_tier_for(self, action_class: str) -> str:
        return self._action_ceilings.get(action_class, self._default_ceiling)

    def route(
        self,
        action_class: str,
        decision_trit: int,
        current_tier: str = "deterministic",
    ) -> RouteDecision:
        """Route a task based on a front-door decision engine's {-1, 0, +1} trit.

        - ``-1``: fail-closed deny before spending any model tokens.
        - ``+1``: resolved at ``current_tier`` (no escalation needed).
        - ``0``: uncertain/borderline — escalate one tier if permitted by the
          action's ``max_effort_tier`` policy ceiling; otherwise quarantine
          (``trit=0``, ``quarantined=True``) for human/operator resolution.
        """
        if isinstance(decision_trit, bool) or decision_trit not in VALID_TRITS:
            raise ValueError(f"decision_trit must be in {{-1, 0, +1}} (got {decision_trit!r})")
        if current_tier not in EFFORT_TIER_RANK:
            raise ValueError(f"invalid current_tier: {current_tier!r}")

        ceiling = self.max_tier_for(action_class)
        ceiling_rank = EFFORT_TIER_RANK[ceiling]
        current_rank = EFFORT_TIER_RANK[current_tier]

        if decision_trit == -1:
            return RouteDecision(
                verdict_trit=-1,
                selected_tier=None,
                escalated=False,
                quarantined=False,
                reason="policy_or_classifier_denied",
            )

        if current_rank > ceiling_rank:
            return RouteDecision(
                verdict_trit=-1,
                selected_tier=None,
                escalated=False,
                quarantined=False,
                reason=f"tier_exceeds_policy_ceiling:{current_tier}>{ceiling}",
            )

        if decision_trit == 1:
            return RouteDecision(
                verdict_trit=1,
                selected_tier=current_tier,
                escalated=False,
                quarantined=False,
                reason=f"resolved_at_{current_tier}",
            )

        # decision_trit == 0: Stigler escalation trigger
        next_rank = current_rank + 1
        if next_rank <= ceiling_rank:
            next_tier = EFFORT_TIERS[next_rank]
            return RouteDecision(
                verdict_trit=0,
                selected_tier=next_tier,
                escalated=True,
                quarantined=False,
                reason=f"stigler_escalated:{current_tier}->{next_tier}",
            )

        return RouteDecision(
            verdict_trit=0,
            selected_tier=None,
            escalated=False,
            quarantined=True,
            reason=f"quarantined_at_policy_ceiling:{ceiling}",
        )


def _summarize_arm(records: Sequence[CostOutcomeRecord]) -> dict[str, Any]:
    n = len(records)
    pass_count = sum(1 for r in records if r.outcome_verdict == 1)
    quarantine_count = sum(1 for r in records if r.outcome_verdict == 0)
    fail_count = sum(1 for r in records if r.outcome_verdict == -1)
    latencies = sorted(r.latency_ms for r in records)
    p99_idx = min(n - 1, max(0, math.ceil(0.99 * n) - 1))
    total_cost = sum(r.estimated_cost_usd for r in records)
    total_tokens = sum(r.tokens_in + r.tokens_out for r in records)
    tiers = sorted({r.effort_tier for r in records}, key=lambda t: EFFORT_TIER_RANK[t])
    return {
        "provider_id": records[0].provider_id,
        "model_id": records[0].model_id,
        "effort_tiers": tiers,
        "task_count": n,
        "pass_count": pass_count,
        "quarantine_count": quarantine_count,
        "fail_count": fail_count,
        "pass_rate": round(pass_count / n, 6),
        "quarantine_rate": round(quarantine_count / n, 6),
        "fail_rate": round(fail_count / n, 6),
        "latency_p50_ms": round(float(statistics.median(latencies)), 4),
        "latency_p99_ms": round(float(latencies[p99_idx]), 4),
        "total_cost_usd": round(total_cost, 8),
        "cost_per_1k_tasks_usd": round((total_cost / n) * 1000.0, 6),
        "total_tokens": total_tokens,
    }


def compare_providers(
    baseline: Sequence[CostOutcomeRecord],
    candidate: Sequence[CostOutcomeRecord],
    *,
    max_pass_rate_drop: float = 0.0,
    max_fail_rate_increase: float = 0.0,
) -> dict[str, Any]:
    """Compare a candidate provider/model against a baseline on matched tasks.

    Returns a canonical ``t81.eval-compare.v1`` report with a deterministic
    ternary promotion verdict:

    - ``-1`` (REJECT): candidate regresses pass rate beyond ``max_pass_rate_drop``
      or increases fail rate beyond ``max_fail_rate_increase``.
    - ``+1`` (PROMOTE): candidate preserves outcome quality AND strictly
      improves cost or p50 latency (or improves pass rate at <= cost & latency).
    - ``0`` (QUARANTINE / REVIEW): neither a regression nor a strict Pareto win
      (e.g., identical cost/latency, or higher cost for better quality, or
      cheaper with higher quarantine rate).
    """
    if not baseline or not candidate:
        raise ValueError("baseline and candidate must both be non-empty")
    _require_finite_nonneg(max_pass_rate_drop, "max_pass_rate_drop")
    _require_finite_nonneg(max_fail_rate_increase, "max_fail_rate_increase")

    base_by_id: dict[str, CostOutcomeRecord] = {}
    for rec in baseline:
        if rec.task_id in base_by_id:
            raise ValueError(f"duplicate baseline task_id: {rec.task_id!r}")
        base_by_id[rec.task_id] = rec

    cand_by_id: dict[str, CostOutcomeRecord] = {}
    for rec in candidate:
        if rec.task_id in cand_by_id:
            raise ValueError(f"duplicate candidate task_id: {rec.task_id!r}")
        cand_by_id[rec.task_id] = rec

    if set(base_by_id) != set(cand_by_id):
        missing = sorted(set(base_by_id) - set(cand_by_id))
        extra = sorted(set(cand_by_id) - set(base_by_id))
        raise ValueError(
            f"matched task_id sets required (missing={missing!r}, extra={extra!r})"
        )

    ordered_ids = sorted(base_by_id)
    base_ordered = [base_by_id[tid] for tid in ordered_ids]
    cand_ordered = [cand_by_id[tid] for tid in ordered_ids]

    base_summary = _summarize_arm(base_ordered)
    cand_summary = _summarize_arm(cand_ordered)

    pass_delta = round(cand_summary["pass_rate"] - base_summary["pass_rate"], 6)
    fail_delta = round(cand_summary["fail_rate"] - base_summary["fail_rate"], 6)
    quarantine_delta = round(
        cand_summary["quarantine_rate"] - base_summary["quarantine_rate"], 6
    )
    cost_delta_usd = round(
        cand_summary["total_cost_usd"] - base_summary["total_cost_usd"], 8
    )
    latency_p50_delta_ms = round(
        cand_summary["latency_p50_ms"] - base_summary["latency_p50_ms"], 4
    )

    cost_ratio: float | None = None
    if base_summary["total_cost_usd"] > 0.0:
        cost_ratio = round(
            cand_summary["total_cost_usd"] / base_summary["total_cost_usd"], 6
        )

    latency_ratio: float | None = None
    if base_summary["latency_p50_ms"] > 0.0:
        latency_ratio = round(
            cand_summary["latency_p50_ms"] / base_summary["latency_p50_ms"], 6
        )

    if pass_delta < -max_pass_rate_drop or fail_delta > max_fail_rate_increase:
        verdict_trit = -1
        verdict_label = "reject"
        reason = "outcome_regression"
    elif (
        cost_delta_usd <= 0.0
        and latency_p50_delta_ms <= 0.0
        and quarantine_delta <= 0.0
        and (cost_delta_usd < 0.0 or latency_p50_delta_ms < 0.0 or pass_delta > 0.0)
    ):
        verdict_trit = 1
        verdict_label = "promote"
        reason = "pareto_improvement"
    else:
        verdict_trit = 0
        verdict_label = "quarantine"
        reason = "tradeoff_requires_review"

    body: dict[str, Any] = {
        "schema": SCHEMA_EVAL_COMPARE_V1,
        "task_ids": ordered_ids,
        "baseline": base_summary,
        "candidate": cand_summary,
        "deltas": {
            "pass_rate_delta": pass_delta,
            "fail_rate_delta": fail_delta,
            "quarantine_rate_delta": quarantine_delta,
            "total_cost_delta_usd": cost_delta_usd,
            "cost_ratio": cost_ratio,
            "latency_p50_delta_ms": latency_p50_delta_ms,
            "latency_p50_ratio": latency_ratio,
        },
        "decision": {
            "verdict_trit": verdict_trit,
            "verdict": verdict_label,
            "reason": reason,
        },
    }
    body["report_sha3_512"] = _sha3_512_prefixed(_canonical_json(body))
    return body
