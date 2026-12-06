"""Tests for DEC-004 Plane 2 `t81.AdvisoryProposer` helper."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "sdk" / "python"))

import t81  # noqa: E402


class TestAdvisoryProposer(unittest.TestCase):
    def test_preflight_short_circuit_fallback_and_quarantine(self) -> None:
        bin_path = Path(os.environ["T81_BIN"]) if os.environ.get("T81_BIN") else t81.cli_path()

        with tempfile.TemporaryDirectory(prefix="t81_advisory_test_") as tmp:
            ws = Path(tmp)
            subprocess.run(
                [str(bin_path), "mcp", "init", "--root", str(ws), "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            policy = ws / "axion_root.apl"
            (ws / "src").mkdir()
            (ws / "config").mkdir()
            src_file = ws / "src" / "app.py"
            cfg_file = ws / "config" / "prod.json"
            src_file.write_text("v = 1\n", encoding="utf-8")
            cfg_file.write_text('{"limit": 10}\n', encoding="utf-8")

            with t81.McpClient(ws, binary=bin_path) as client:
                proposer = t81.AdvisoryProposer(client, policy, agent_id="neural-helper")

                # 1. Immutable axion_root.apl must short-circuit BEFORE invoking neural_fn
                called = False

                def should_not_run(_p: Path, _pf: dict) -> t81.AdvisoryProposal:
                    nonlocal called
                    called = True
                    return t81.AdvisoryProposal(proposed_content="hacked")

                imm = proposer.propose_and_apply(
                    policy,
                    neural_fn=should_not_run,
                    fallback_fn=lambda _p: t81.AdvisoryProposal(proposed_content="fb"),
                )
                self.assertFalse(called)
                self.assertFalse(imm.model_invoked)
                self.assertEqual(imm.trit, -1)
                self.assertFalse(imm.decision_reason["flippable"])

                # 2. Failing neural proposer must cleanly invoke deterministic fallback on allow-path
                def broken_neural(_p: Path, _pf: dict) -> t81.AdvisoryProposal:
                    raise RuntimeError("model timeout")

                ok = proposer.propose_and_apply(
                    src_file,
                    neural_fn=broken_neural,
                    fallback_fn=lambda _p: t81.AdvisoryProposal(
                        proposed_content="v = 2\n",
                        justification="deterministic safe bump",
                    ),
                )
                self.assertTrue(ok.used_fallback)
                self.assertTrue(ok.model_invoked)
                self.assertEqual(ok.trit, 1)
                self.assertEqual(ok.verdict, "Allow")
                self.assertTrue(ok.receipt_canonfs_ref)
                self.assertEqual(src_file.read_text(encoding="utf-8"), "v = 2\n")

                # 3. Stochastic proposal on defer-path lands in CanonFS quarantine with advisory metadata
                def stochastic_cfg(_p: Path, _pf: dict) -> t81.AdvisoryProposal:
                    return t81.AdvisoryProposal(
                        proposed_content='{"limit": 50}\n',
                        justification="Estimated 5x traffic spike",
                        alternatives=("Keep limit=10 and scale horizontally",),
                        source_plane="stochastic",
                        reproducibility_class="seeded_probabilistic",
                    )

                q = proposer.propose_and_apply(
                    cfg_file,
                    neural_fn=stochastic_cfg,
                    fallback_fn=lambda _p: t81.AdvisoryProposal(proposed_content='{"limit": 10}\n'),
                    read_dependencies=[src_file],
                )
                self.assertFalse(q.used_fallback)
                self.assertEqual(q.trit, 0)
                self.assertEqual(q.verdict, "Defer")
                self.assertTrue(q.quarantine_canonfs_ref)
                self.assertTrue(q.receipt_canonfs_ref)
                # Live config untouched
                self.assertEqual(cfg_file.read_text(encoding="utf-8"), '{"limit": 10}\n')


if __name__ == "__main__":
    unittest.main()
