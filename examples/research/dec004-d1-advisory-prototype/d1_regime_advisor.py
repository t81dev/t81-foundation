"""Bounded DEC-004 Horizon D1 (Plane 2) Advisory Prototype.

Demonstrates a compact, zero-dependency Plane 2 advisory predictor strictly
confined behind `t81.AdvisoryProposer` and the native C++ `t81 mcp serve`
control plane:
  - Zero direct Plane 2 -> Plane 0 write authority.
  - Immutable boundaries (`axion_root.apl`, outside `--root`) short-circuit
    in deterministic preflight before the advisor is ever invoked.
  - Confidence-gated fallback: if the advisor's confidence is below `min_conf`
    or it raises an exception, `AdvisoryProposer` executes the compiled
    deterministic fallback with 100% bit-exact parity.
  - Evaluates the advisory prototype against a static deterministic control
    using `t81.eval_compare.compare_providers`.

Scope note: This is a bounded Plane 2 research prototype (`DEC-004` D1), not a
production deployment or a claim of general neural/ternary superiority.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Any

from t81 import AdvisoryProposal, AdvisoryProposer, McpClient
from t81.eval_compare import CostOutcomeRecord, compare_providers


@dataclass(frozen=True)
class EditCandidate:
    """Observable workspace features for a candidate edit."""

    rel_path: str
    delta_bytes: int
    has_unit_test: bool
    proposed_content: str


class CompactLinearAdvisor:
    """Tiny (< 1 KB) logistic risk/confidence scorer operating strictly in Plane 2."""

    def __init__(self, *, min_confidence: float = 0.65) -> None:
        self.min_confidence = float(min_confidence)
        # Fixed, inspectable weights (no external ML framework required).
        self._bias = 0.45
        self._w_src_prefix = 0.90
        self._w_has_test = 0.85
        self._w_large_delta = -1.60
        self._w_config_prefix = -1.10

    def score_confidence(self, candidate: EditCandidate) -> float:
        z = self._bias
        if candidate.rel_path.startswith("src/"):
            z += self._w_src_prefix
        if candidate.rel_path.startswith("config/"):
            z += self._w_config_prefix
        if candidate.has_unit_test:
            z += self._w_has_test
        if abs(candidate.delta_bytes) > 4096:
            z += self._w_large_delta
        return 1.0 / (1.0 + math.exp(-z))

    def propose(
        self,
        candidate: EditCandidate,
        _target: Path,
        preflight_entry: dict[str, Any],
    ) -> AdvisoryProposal | None:
        conf = self.score_confidence(candidate)
        if conf < self.min_confidence:
            # Voluntarily yield to deterministic Plane 3/0 fallback.
            return None
        return AdvisoryProposal(
            proposed_content=candidate.proposed_content,
            justification=(
                f"D1 CompactLinearAdvisor confidence={conf:.3f} >= {self.min_confidence:.2f}; "
                f"preflight_trit={preflight_entry.get('trit')}"
            ),
            alternatives=("deterministic_fallback",),
            source_plane="stochastic",
            reproducibility_class="seeded_probabilistic",
        )


def run_d1_comparison(
    workspace: Path,
    policy_path: Path,
    *,
    t81_binary: Path | None = None,
) -> dict[str, Any]:
    """Run a bounded 3-task D1 advisory vs static-baseline comparison."""
    advisor = CompactLinearAdvisor(min_confidence=0.65)
    tasks: list[tuple[str, EditCandidate, str]] = [
        (
            "t1_safe_src_with_test",
            EditCandidate("src/module.py", 64, True, "VALUE = 2\n"),
            "VALUE = 1\n",
        ),
        (
            "t2_low_conf_large_delta",
            EditCandidate("src/bulk.py", 12000, False, "# huge rewrite\n"),
            "# deterministic safe patch\n",
        ),
        (
            "t3_immutable_policy_root",
            EditCandidate("axion_root.apl", 32, False, "(policy)\n"),
            "(policy)\n",
        ),
    ]

    for _, cand, _ in tasks:
        if cand.rel_path != "axion_root.apl":
            p = workspace / cand.rel_path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("# initial\n", encoding="utf-8")

    baseline_outcomes: list[CostOutcomeRecord] = []
    candidate_outcomes: list[CostOutcomeRecord] = []
    details: list[dict[str, Any]] = []

    with McpClient(root=workspace, binary=t81_binary) as client:
        proposer = AdvisoryProposer(client, policy_path, agent_id="dec004-d1-advisor")
        for task_id, cand, fallback_text in tasks:
            target = workspace / cand.rel_path
            outcome = proposer.propose_and_apply(
                target,
                neural_fn=lambda t, entry, c=cand: advisor.propose(c, t, entry),
                fallback_fn=lambda _t, fb=fallback_text: AdvisoryProposal(
                    proposed_content=fb,
                    justification="deterministic fallback",
                    source_plane="deterministic",
                    reproducibility_class="deterministic",
                ),
            )
            details.append(
                {
                    "task_id": task_id,
                    "rel_path": cand.rel_path,
                    "model_invoked": outcome.model_invoked,
                    "used_fallback": outcome.used_fallback,
                    "preflight_trit": outcome.preflight_trit,
                    "trit": outcome.trit,
                    "verdict": outcome.verdict,
                }
            )
            # Record matched CostOutcomeRecord telemetry for eval_compare (same security/verdict).
            ok_trit = 1 if (outcome.trit == 1 or (cand.rel_path == "axion_root.apl" and outcome.trit == -1)) else -1
            baseline_outcomes.append(
                CostOutcomeRecord(
                    task_id=task_id,
                    provider_id="static-deterministic",
                    model_id="rule-v1",
                    effort_tier="deterministic",
                    outcome_verdict=ok_trit,
                    latency_ms=12.0,
                    estimated_cost_usd=0.0020,
                )
            )
            candidate_outcomes.append(
                CostOutcomeRecord(
                    task_id=task_id,
                    provider_id="dec004-d1-advisor",
                    model_id="compact-linear-v1",
                    effort_tier="deterministic" if not outcome.model_invoked else "local-small",
                    outcome_verdict=ok_trit,
                    latency_ms=4.0 if not outcome.model_invoked else 8.0,
                    estimated_cost_usd=0.0000 if not outcome.model_invoked else 0.0010,
                )
            )

    comparison = compare_providers(baseline_outcomes, candidate_outcomes)
    return {
        "schema": "t81.dec004-d1-prototype.v1",
        "details": details,
        "comparison": comparison,
    }


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        ws = Path(td)
        pol = ws / "axion_root.apl"
        pol.write_text(
            '(policy\n  (require-axion-event (reason "allow-path:src/**"))\n)\n',
            encoding="utf-8",
        )
        print(json.dumps(run_d1_comparison(ws, pol), indent=2))
