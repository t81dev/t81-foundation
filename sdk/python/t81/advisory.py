"""DEC-004 Plane 2 advisory-only proposer helper for stochastic/neural agents.

Wires a stochastic or neural proposer cleanly into T81's deterministic control
plane while enforcing three hard invariants:
  1. Zero direct write authority: all mutations go through `t81.tx_begin(isolated=True)`
     -> `t81.tx_commit(...)` under an Axion `.apl` policy.
  2. Explicit `reproducibility_class` (`deterministic`, `seeded_probabilistic`,
     or `external_probabilistic`) and `source_plane` declaration on every commit.
  3. Deterministic preflight short-circuit (avoids model calls on immutable/denied
     targets) and mandatory deterministic fallback if the neural proposer fails.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Sequence

from .mcp_client import McpClient

VALID_PLANES = frozenset(("deterministic", "stochastic", "hybrid"))
VALID_REPRO_CLASSES = frozenset(
    ("deterministic", "seeded_probabilistic", "external_probabilistic")
)


@dataclass(frozen=True)
class AdvisoryProposal:
    """Candidate edit produced by a Plane 2 advisory proposer."""

    proposed_content: str
    justification: str = ""
    alternatives: tuple[str, ...] = ()
    source_plane: str = "stochastic"
    reproducibility_class: str = "external_probabilistic"

    def __post_init__(self) -> None:
        if self.source_plane not in VALID_PLANES:
            raise ValueError(f"invalid source_plane: {self.source_plane!r}")
        if self.reproducibility_class not in VALID_REPRO_CLASSES:
            raise ValueError(f"invalid reproducibility_class: {self.reproducibility_class!r}")


@dataclass(frozen=True)
class AdvisoryOutcome:
    """Result of evaluating and submitting an advisory proposal through T81."""

    used_fallback: bool
    model_invoked: bool
    preflight_trit: int
    trit: int
    verdict: str
    receipt_canonfs_ref: str
    quarantine_canonfs_ref: str
    decision_reason: dict[str, Any]
    commit_result: dict[str, Any] | None


class AdvisoryProposer:
    """DEC-004 Plane 2 bridge between neural/stochastic proposers and T81 MCP."""

    def __init__(
        self,
        client: McpClient,
        policy_path: str | Path,
        *,
        agent_id: str = "advisory-proposer",
        backup_dir: str | Path | None = None,
    ) -> None:
        self._client = client
        self._policy_path = Path(policy_path)
        self._agent_id = agent_id
        self._backup_dir = (
            Path(backup_dir) if backup_dir is not None else (client.root / ".t81_advisory_bk")
        )

    def propose_and_apply(
        self,
        target_path: str | Path,
        *,
        neural_fn: Callable[[Path, dict[str, Any]], AdvisoryProposal | None],
        fallback_fn: Callable[[Path], AdvisoryProposal],
        read_dependencies: Sequence[str | Path] = (),
    ) -> AdvisoryOutcome:
        target = Path(target_path)

        # 1. Zero-side-effect deterministic preflight before spending model tokens.
        pf = self._client.policy_preflight(self._policy_path, [target])
        if not pf.get("ok") or not pf.get("results"):
            return AdvisoryOutcome(
                used_fallback=False,
                model_invoked=False,
                preflight_trit=-1,
                trit=-1,
                verdict="Deny",
                receipt_canonfs_ref="",
                quarantine_canonfs_ref="",
                decision_reason={"fired_constraint": pf.get("code", "PREFLIGHT_ERROR")},
                commit_result=None,
            )
        entry = pf["results"][0]
        pf_trit = int(entry["trit"])
        pf_reason = dict(entry.get("decision_reason") or {})
        if pf_trit == -1 and not pf_reason.get("flippable", False):
            # Immutable boundary (e.g. axion_root.apl or PathJail): fail closed without model call.
            return AdvisoryOutcome(
                used_fallback=False,
                model_invoked=False,
                preflight_trit=-1,
                trit=-1,
                verdict="Deny",
                receipt_canonfs_ref="",
                quarantine_canonfs_ref="",
                decision_reason=pf_reason,
                commit_result=None,
            )

        # 2. Pin read-set dependencies before calling the proposer.
        read_hashes: dict[str, str] = {}
        for dep in read_dependencies:
            dep_str = str(dep)
            hres = self._client.call("t81.determinism_hash", {"path": dep_str})
            if not hres.get("ok"):
                return AdvisoryOutcome(
                    used_fallback=False,
                    model_invoked=False,
                    preflight_trit=pf_trit,
                    trit=-1,
                    verdict="Deny",
                    receipt_canonfs_ref="",
                    quarantine_canonfs_ref="",
                    decision_reason={"fired_constraint": "ERR_READ_DEP_UNAVAILABLE"},
                    commit_result=None,
                )
            read_hashes[dep_str] = str(hres["sha3_512"])

        # 3. Invoke Plane 2 neural/stochastic proposer with mandatory deterministic fallback.
        used_fallback = False
        proposal: AdvisoryProposal | None = None
        try:
            proposal = neural_fn(target, entry)
        except Exception:
            proposal = None
        if proposal is None:
            used_fallback = True
            fb = fallback_fn(target)
            proposal = AdvisoryProposal(
                proposed_content=fb.proposed_content,
                justification=fb.justification or "deterministic fallback invoked",
                alternatives=fb.alternatives,
                source_plane="deterministic",
                reproducibility_class="deterministic",
            )

        # 4. Stage in isolated transaction and submit through Axion fail-closed commit.
        tx = self._client.tx_begin(
            target_path=target,
            backup_dir=self._backup_dir,
            agent_id=self._agent_id,
            isolated=True,
        )
        if not tx.get("ok"):
            return AdvisoryOutcome(
                used_fallback=used_fallback,
                model_invoked=True,
                preflight_trit=pf_trit,
                trit=-1,
                verdict="Deny",
                receipt_canonfs_ref="",
                quarantine_canonfs_ref="",
                decision_reason={"fired_constraint": "ERR_TX_BEGIN_FAILED"},
                commit_result=tx,
            )

        Path(tx["staging_path"]).write_text(proposal.proposed_content, encoding="utf-8")
        # Respect Three-Plane invariant (PlaneTransitionInvariant):
        # direct stochastic -> deterministic bypass is forbidden; stochastic proposals
        # transition into the hybrid reconciliation plane, while deterministic fallbacks
        # stay on the deterministic execution path.
        if proposal.source_plane == "deterministic":
            target_plane = "deterministic"
            transition_kind = "execution_path"
        elif proposal.source_plane == "stochastic":
            target_plane = "hybrid"
            transition_kind = "transition_path"
        else:
            target_plane = "deterministic"
            transition_kind = "transition_path"
        commit = self._client.tx_commit(
            tx_id=tx["tx_id"],
            policy_path=self._policy_path,
            agent_id=self._agent_id,
            source_plane=proposal.source_plane,
            target_plane=target_plane,
            transition_kind=transition_kind,
            reproducibility_class=proposal.reproducibility_class,
            expected_read_hashes=read_hashes if read_hashes else None,
            justification=proposal.justification or None,
            alternatives=proposal.alternatives if proposal.alternatives else None,
        )
        return AdvisoryOutcome(
            used_fallback=used_fallback,
            model_invoked=True,
            preflight_trit=pf_trit,
            trit=int(commit.get("trit", -1)),
            verdict=str(commit.get("verdict", "Deny")),
            receipt_canonfs_ref=str(commit.get("receipt_canonfs_ref", "")),
            quarantine_canonfs_ref=str(commit.get("quarantine_canonfs_ref", "")),
            decision_reason=dict(commit.get("decision_reason") or {}),
            commit_result=commit,
        )
