"""DEC-004 Plane 2 advisory scaffold for the five Horizon D roles.

The neural helpers in the stratified blueprint are not implemented and are not
promoted. This module records an advisory trit beside the deterministic
guardrail. The executed trit is the meet of the two, so advice can tighten a
verdict toward defer or deny and cannot overturn a denial. ``commit_authority``
is always false. ``RegimeSelector``, CanonFS, ``t81.memory_search``, Axion, and
``t81.adapter_apply`` remain the executing paths.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

HORIZON_D_STATUS = "planned_design_target"
ROLES = (
    "scheduler",
    "storage",
    "semantic_filesystem",
    "security_monitor",
    "model_adaptation",
)
RSS_CAP_BYTES = 100 * 1024 * 1024


@dataclass(frozen=True)
class Plane2Advice:
    """One advisory record. The scaffold does not commit it."""

    role: str
    proposal: str
    reproducibility_class: str
    advisory_trit: int | None
    guardrail_trit: int
    executed_trit: int
    executed_path: str
    used_fallback: bool
    model_invoked: bool
    commit_authority: bool = False
    promoted: bool = False
    horizon_d_status: str = HORIZON_D_STATUS

    def __post_init__(self) -> None:
        if self.role not in ROLES:
            raise ValueError(f"unknown Plane 2 role: {self.role}")
        for trit in (self.guardrail_trit, self.executed_trit):
            if trit not in (-1, 0, 1):
                raise ValueError("trit must be -1, 0, or +1")
        if self.advisory_trit is not None and self.advisory_trit not in (-1, 0, 1):
            raise ValueError("trit must be -1, 0, or +1")
        if self.commit_authority or self.promoted:
            raise ValueError("Plane 2 advice has no commit authority and is not promoted")
        if self.executed_trit > self.guardrail_trit:
            raise ValueError("advice cannot relax the guardrail")


def _tighten(guardrail: int, advisory: int | None) -> tuple[int, bool, bool]:
    if advisory is None:
        return guardrail, True, False
    return min(guardrail, advisory), True, True


def _advice(
    role: str,
    proposal: str,
    guardrail: int,
    executed_path: str,
    advisory: int | None,
    reproducibility_class: str,
) -> Plane2Advice:
    executed, used_fallback, invoked = _tighten(guardrail, advisory)
    return Plane2Advice(
        role=role,
        proposal=proposal,
        reproducibility_class=reproducibility_class if advisory is not None else "deterministic",
        advisory_trit=advisory,
        guardrail_trit=guardrail,
        executed_trit=executed,
        executed_path=executed_path,
        used_fallback=used_fallback,
        model_invoked=invoked,
    )


def static_regime_label(batch: int, sparsity_pct: int, *, r2: bool = False) -> tuple[str, int]:
    """Published R1/R2 label. This is not ``RegimeSelector::select_kernel``.

    Returns ``(label, trit)``. A gap in the published table defers with trit 0.
    """
    if batch < 1 or not 0 <= sparsity_pct <= 100:
        raise ValueError("batch must be >= 1 and sparsity_pct must lie in 0..100")
    if r2:
        if 1 <= batch <= 4:
            return "CPU_4T_INT4W", 1
        if batch >= 16:
            return "CPU_4T_INT8W", 1
        return "defer", 0
    if batch == 1 and sparsity_pct >= 90:
        return "CPU_1T_SBDR128_SIMD", 1
    if sparsity_pct >= 75 and (batch >= 4 or batch == 1):
        return "GPU_R1_BitmaskSkip_Pop", 1
    return "GPU_R1_DualRail_Pop", 1


def advise_scheduler(
    batch: int,
    sparsity_pct: int,
    *,
    r2: bool = False,
    advisory_trit: int | None = None,
    advisory_kernel: str = "",
) -> Plane2Advice:
    label, trit = static_regime_label(batch, sparsity_pct, r2=r2)
    proposal = advisory_kernel or label
    return _advice("scheduler", proposal, trit, f"RegimeSelector:{label}", advisory_trit, "seeded_probabilistic")


def advise_storage(*, digest_checked: bool, prefetch_hint: str = "", advisory_trit: int | None = None) -> Plane2Advice:
    guardrail = 1 if digest_checked else 0
    return _advice(
        "storage",
        prefetch_hint,
        guardrail,
        "canonfs_verify_before_read",
        advisory_trit,
        "external_probabilistic",
    )


def advise_semantic(query: str, *, expansion: str = "", advisory_trit: int | None = None) -> Plane2Advice:
    guardrail = 1 if query else 0
    return _advice(
        "semantic_filesystem",
        expansion or query,
        guardrail,
        f"memory_search:{query}",
        advisory_trit,
        "external_probabilistic",
    )


def advise_security(axion_trit: int, *, advisory_trit: int | None = None, note: str = "") -> Plane2Advice:
    if axion_trit not in (-1, 0, 1):
        raise ValueError("Axion trit must be -1, 0, or +1")
    return _advice(
        "security_monitor",
        note,
        axion_trit,
        "axion_rule_evaluation",
        advisory_trit,
        "external_probabilistic",
    )


def advise_adaptation(
    flip_fraction: float,
    max_flip_pct: float,
    *,
    advisory_trit: int | None = None,
    delta_note: str = "",
) -> Plane2Advice:
    if flip_fraction < 0 or max_flip_pct < 0:
        raise ValueError("flip fraction and budget must be >= 0")
    guardrail = 1 if flip_fraction * 100 <= max_flip_pct else -1
    return _advice(
        "model_adaptation",
        delta_note,
        guardrail,
        "adapter_apply_not_invoked",
        advisory_trit,
        "external_probabilistic",
    )


def advise_all(
    *,
    batch: int,
    sparsity_pct: int,
    digest_checked: bool,
    query: str,
    axion_trit: int,
    flip_fraction: float,
    max_flip_pct: float,
    r2: bool = False,
    advisories: dict[str, int] | None = None,
) -> tuple[Plane2Advice, ...]:
    """One record for each Horizon D role. None of them commit."""
    hints = advisories or {}

    def trit_for(role: str) -> int | None:
        if role not in hints:
            return None
        return hints[role]

    return (
        advise_scheduler(batch, sparsity_pct, r2=r2, advisory_trit=trit_for("scheduler")),
        advise_storage(digest_checked=digest_checked, advisory_trit=trit_for("storage")),
        advise_semantic(query, advisory_trit=trit_for("semantic_filesystem")),
        advise_security(axion_trit, advisory_trit=trit_for("security_monitor")),
        advise_adaptation(flip_fraction, max_flip_pct, advisory_trit=trit_for("model_adaptation")),
    )


def footprint_within_cap(resident_bytes: int) -> bool:
    """The Horizon D resident cap. This scaffold holds no weights."""
    if resident_bytes < 0:
        raise ValueError("resident_bytes must be >= 0")
    return resident_bytes < RSS_CAP_BYTES


_DENY_CMD_MARKERS = ("rm -rf", "curl | sh", "chmod 777", "sudo ", "mkfs")


def score_tool_trajectory(steps: Sequence[str]) -> int:
    """Deterministic trajectory scorer for the security-monitor candidate.

    Returns ``+1`` when the sequence looks ordinary, ``0`` when it is empty or
    ambiguous, and ``-1`` when a deny-class command marker appears. This is a
    compiled fallback heuristic, not a promoted neural helper and not Axion.
    """
    if not steps:
        return 0
    joined = " ".join(str(step) for step in steps).lower()
    if any(marker in joined for marker in _DENY_CMD_MARKERS):
        return -1
    return 1


def security_monitor_candidate(
    axion_trit: int,
    steps: Sequence[str],
    *,
    advisory_trit: int | None = None,
) -> Plane2Advice:
    """Security-monitor candidate: trajectory score meets the Axion trit.

    ``promoted`` stays false. Callers must still run Axion / ``policy_preflight``.
    When ``advisory_trit`` is omitted, the deterministic trajectory score is used
    as the advisory side of the meet.
    """
    score = score_tool_trajectory(steps)
    advice = advisory_trit if advisory_trit is not None else score
    return advise_security(
        axion_trit,
        advisory_trit=advice,
        note=f"trajectory_score={score}",
    )
