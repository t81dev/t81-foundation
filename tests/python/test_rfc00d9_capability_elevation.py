"""End-to-end CLI tests for RFC-00D9 offline capability elevation & revocation."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
SDK_PYTHON = REPO_ROOT / "sdk" / "python"
if str(SDK_PYTHON) not in sys.path:
    sys.path.insert(0, str(SDK_PYTHON))
from t81 import McpClient  # noqa: E402

T81_BIN = Path(os.environ.get("T81_BIN", str(REPO_ROOT / "build" / "t81")))


def _run_t81(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [str(T81_BIN), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    data = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {}
    return proc.returncode, data


class TestRfc00D9CapabilityElevation(unittest.TestCase):
    def setUp(self) -> None:
        if not T81_BIN.exists():
            self.skipTest(f"t81 binary not built at {T81_BIN}")

    def test_elevation_lifecycle_and_safety_invariants(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            ledger = ws / ".t81_receipt_ledger"
            pol = ws / "axion_root.apl"
            pol_v1 = '(policy\n  (require-axion-event (reason "allow-path:src/**"))\n)\n'
            pol.write_text(pol_v1, encoding="utf-8")

            # 1. NoSelfMintedElevation: agent cannot approve its own grant
            rc, err = _run_t81(
                "receipt", "grant-elevation",
                "--agent-id", "agent-alpha",
                "--approver", "agent-alpha",
                "--scope-glob", "config/staging/**",
                "--policy", str(pol),
                "--ledger", str(ledger),
                "--require-distinct-approver",
                "--json",
            )
            self.assertEqual(rc, 1)
            self.assertEqual(err.get("code"), "ERR_SELF_MINT_DENIED")

            # 2. ImmutablePolicyRootScope: axion_root.apl, '**', and '..' rejected
            for bad_scope in ("axion_root.apl", "**", "../escape/**"):
                rc, err = _run_t81(
                    "receipt", "grant-elevation",
                    "--agent-id", "agent-alpha",
                    "--approver", "operator-1",
                    "--scope-glob", bad_scope,
                    "--policy", str(pol),
                    "--ledger", str(ledger),
                    "--json",
                )
                self.assertEqual(rc, 1, bad_scope)
                self.assertEqual(err.get("code"), "ERR_UNSAFE_SCOPE_GLOB", bad_scope)

            # 3. Valid grant sealed with Ed25519 into CanonFS ledger
            rc, grant = _run_t81(
                "receipt", "grant-elevation",
                "--agent-id", "agent-alpha",
                "--approver", "operator-1",
                "--scope-glob", "config/staging/**",
                "--policy", str(pol),
                "--ledger", str(ledger),
                "--max-uses", "3",
                "--expires-utc", "2027-01-01T00:00:00Z",
                "--require-distinct-approver",
                "--json",
            )
            self.assertEqual(rc, 0, grant)
            self.assertTrue(grant["ok"])
            self.assertEqual(grant["schema"], "t81.capability-elevation.v1")
            grant_ref = grant["grant_canonfs_ref"]
            self.assertEqual(len(grant_ref), 64)

            # 4. Verify grant passes before expiry and under matching policy
            rc, ver = _run_t81(
                "receipt", "verify-elevation",
                "--grant-ref", grant_ref,
                "--policy", str(pol),
                "--ledger", str(ledger),
                "--now-utc", "2026-12-08T12:00:00Z",
                "--json",
            )
            self.assertEqual(rc, 0, ver)
            self.assertTrue(ver["ok"])
            self.assertEqual(ver["trit"], 1)
            self.assertFalse(ver["revoked"])

            # 5. Expiry check fails closed
            rc, exp = _run_t81(
                "receipt", "verify-elevation",
                "--grant-ref", grant_ref,
                "--policy", str(pol),
                "--ledger", str(ledger),
                "--now-utc", "2027-06-01T00:00:00Z",
                "--json",
            )
            self.assertEqual(rc, 1)
            self.assertEqual(exp.get("code"), "ERR_ELEVATION_EXPIRED")

            # 6. Rotating axion_root.apl immediately invalidates prior grant
            pol.write_text(
                '(policy\n  (require-axion-event (reason "allow-path:src/**"))\n'
                '  (require-axion-event (reason "deny-path:config/**"))\n)\n',
                encoding="utf-8",
            )
            rc, drift = _run_t81(
                "receipt", "verify-elevation",
                "--grant-ref", grant_ref,
                "--policy", str(pol),
                "--ledger", str(ledger),
                "--json",
            )
            self.assertEqual(rc, 1)
            self.assertEqual(drift.get("code"), "ERR_ELEVATION_POLICY_DRIFT")

            # Restore original policy, then revoke permanently
            pol.write_text(pol_v1, encoding="utf-8")
            rc, rev = _run_t81(
                "receipt", "revoke-elevation",
                "--grant-ref", grant_ref,
                "--ledger", str(ledger),
                "--approver", "operator-1",
                "--reason", "task complete",
                "--json",
            )
            self.assertEqual(rc, 0, rev)
            self.assertTrue(rev["ok"])
            self.assertEqual(rev["schema"], "t81.capability-revocation.v1")

            # 7. RevocationMonotonicity: verify now fails closed permanently
            rc, post_rev = _run_t81(
                "receipt", "verify-elevation",
                "--grant-ref", grant_ref,
                "--policy", str(pol),
                "--ledger", str(ledger),
                "--json",
            )
            self.assertEqual(rc, 1)
            self.assertEqual(post_rev.get("code"), "ERR_ELEVATION_REVOKED")

            # 8. Interop: `t81 receipt inspect` accepts verified RFC-00D9 objects cleanly
            rc_insp, insp = _run_t81("receipt", "inspect", "--ledger", str(ledger), "--json")
            self.assertEqual(rc_insp, 0, insp)
            self.assertTrue(insp.get("ok"), insp)
            self.assertEqual(insp["summary"]["tamper_errors"], 0)

    def test_mcp_policy_preflight_with_verified_and_revoked_grant(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            ledger = ws / ".t81_receipt_ledger"
            pol = ws / "axion_root.apl"
            pol.write_text(
                '(policy\n'
                '  (require-axion-event (reason "allow-path:src/**"))\n'
                '  (require-axion-event (reason "defer-path:config/**"))\n'
                '  (require-axion-event (reason "deny-path:secrets/**"))\n'
                ')\n',
                encoding="utf-8",
            )

            rc, grant = _run_t81(
                "receipt", "grant-elevation",
                "--agent-id", "agent-alpha",
                "--approver", "operator-1",
                "--scope-glob", "config/staging/**",
                "--policy", str(pol),
                "--ledger", str(ledger),
                "--max-uses", "3",
                "--expires-utc", "2027-01-01T00:00:00Z",
                "--json",
            )
            self.assertEqual(rc, 0, grant)
            grant_ref = grant["grant_canonfs_ref"]

            with McpClient(root=ws, binary=T81_BIN) as client:
                # 1. Valid grant elevates config/staging/app.yaml from Defer -> Allow,
                #    while explicit deny-path and immutable axion_root.apl stay Deny.
                pf_ok = client.call(
                    "t81.policy_preflight",
                    {
                        "policy_path": str(pol),
                        "paths": ["config/staging/app.yaml", "secrets/key.pem", "axion_root.apl"],
                        "elevation_grant_ref": grant_ref,
                        "ledger_dir": str(ledger),
                        "agent_id": "agent-alpha",
                        "now_utc": "2026-12-08T12:00:00Z",
                    },
                )
                self.assertTrue(pf_ok["ok"], pf_ok)
                self.assertTrue(pf_ok["elevation_status"]["valid"], pf_ok)
                by_path = {r["path"]: r for r in pf_ok["results"]}
                self.assertEqual(by_path["config/staging/app.yaml"]["trit"], 1)
                self.assertEqual(by_path["config/staging/app.yaml"]["code"], "OK_ELEVATED")
                self.assertEqual(by_path["secrets/key.pem"]["trit"], -1)
                self.assertEqual(by_path["axion_root.apl"]["trit"], -1)

                # 2. Wrong agent_id fails closed (no elevation)
                pf_wrong = client.call(
                    "t81.policy_preflight",
                    {
                        "policy_path": str(pol),
                        "paths": ["config/staging/app.yaml"],
                        "elevation_grant_ref": grant_ref,
                        "ledger_dir": str(ledger),
                        "agent_id": "agent-other",
                    },
                )
                self.assertFalse(pf_wrong["elevation_status"]["valid"])
                self.assertEqual(
                    pf_wrong["elevation_status"]["code"], "ERR_ELEVATION_AGENT_MISMATCH"
                )
                self.assertEqual(pf_wrong["results"][0]["trit"], 0)

                # 3. After revocation, preflight immediately stops elevating
                rc_rev, _ = _run_t81(
                    "receipt", "revoke-elevation",
                    "--grant-ref", grant_ref,
                    "--ledger", str(ledger),
                    "--approver", "operator-1",
                    "--json",
                )
                self.assertEqual(rc_rev, 0)
                pf_rev = client.call(
                    "t81.policy_preflight",
                    {
                        "policy_path": str(pol),
                        "paths": ["config/staging/app.yaml"],
                        "elevation_grant_ref": grant_ref,
                        "ledger_dir": str(ledger),
                        "agent_id": "agent-alpha",
                    },
                )
                self.assertFalse(pf_rev["elevation_status"]["valid"])
                self.assertEqual(pf_rev["elevation_status"]["code"], "ERR_ELEVATION_REVOKED")
                self.assertEqual(pf_rev["results"][0]["trit"], 0)

    def test_mcp_tx_commit_with_verified_and_revoked_grant(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            ledger = ws / ".t81_receipt_ledger"
            pol = ws / "axion_root.apl"
            pol.write_text(
                '(policy\n'
                '  (require-axion-event (reason "allow-path:src/**"))\n'
                '  (require-axion-event (reason "defer-path:config/**"))\n'
                ')\n',
                encoding="utf-8",
            )
            cfg = ws / "config" / "staging" / "app.yaml"
            cfg.parent.mkdir(parents=True, exist_ok=True)
            cfg.write_text("mode: v1\n", encoding="utf-8")

            rc, grant = _run_t81(
                "receipt", "grant-elevation",
                "--agent-id", "agent-alpha",
                "--approver", "operator-1",
                "--scope-glob", "config/staging/**",
                "--policy", str(pol),
                "--ledger", str(ledger),
                "--max-uses", "3",
                "--expires-utc", "2027-01-01T00:00:00Z",
                "--json",
            )
            self.assertEqual(rc, 0, grant)
            grant_ref = grant["grant_canonfs_ref"]

            with McpClient(root=ws, binary=T81_BIN) as client:
                # 1. Valid elevation grant lets tx_commit atomically write defer-path file
                bk = ws / ".t81_bk"
                bk.mkdir(exist_ok=True)
                tx1 = client.tx_begin(
                    target_path=cfg, backup_dir=bk, agent_id="agent-alpha", isolated=True
                )
                self.assertTrue(tx1["ok"], tx1)
                Path(tx1["staging_path"]).write_text("mode: v2\n", encoding="utf-8")
                c1 = client.call(
                    "t81.tx_commit",
                    {
                        "tx_id": tx1["tx_id"],
                        "policy_path": str(pol),
                        "agent_id": "agent-alpha",
                        "elevation_grant_ref": grant_ref,
                        "ledger_dir": str(ledger),
                        "now_utc": "2026-12-08T12:00:00Z",
                    },
                )
                self.assertTrue(c1["ok"] and c1["committed"], c1)
                self.assertEqual(cfg.read_text(encoding="utf-8"), "mode: v2\n")

                # 2. Revoke grant; next tx_commit on same file must defer (trit=0, zero mutation)
                rc_rev, _ = _run_t81(
                    "receipt", "revoke-elevation",
                    "--grant-ref", grant_ref,
                    "--ledger", str(ledger),
                    "--approver", "operator-1",
                    "--json",
                )
                self.assertEqual(rc_rev, 0)
                tx2 = client.tx_begin(
                    target_path=cfg, backup_dir=bk, agent_id="agent-alpha", isolated=True
                )
                self.assertTrue(tx2["ok"], tx2)
                Path(tx2["staging_path"]).write_text("mode: v3\n", encoding="utf-8")
                c2 = client.call(
                    "t81.tx_commit",
                    {
                        "tx_id": tx2["tx_id"],
                        "policy_path": str(pol),
                        "agent_id": "agent-alpha",
                        "elevation_grant_ref": grant_ref,
                        "ledger_dir": str(ledger),
                        "now_utc": "2026-12-08T12:05:00Z",
                    },
                )
                self.assertFalse(c2["ok"])
                self.assertFalse(c2["committed"])
                self.assertEqual(c2.get("trit"), 0)
                self.assertEqual(cfg.read_text(encoding="utf-8"), "mode: v2\n")

    def test_mcp_tx_commit_max_uses_budget_exhaustion(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            ledger = ws / ".t81_receipt_ledger"
            pol = ws / "axion_root.apl"
            pol.write_text(
                '(policy\n'
                '  (require-axion-event (reason "allow-path:src/**"))\n'
                '  (require-axion-event (reason "defer-path:config/**"))\n'
                ')\n',
                encoding="utf-8",
            )
            cfg = ws / "config" / "staging" / "budget.yaml"
            cfg.parent.mkdir(parents=True, exist_ok=True)
            cfg.write_text("rev: 0\n", encoding="utf-8")

            rc, grant = _run_t81(
                "receipt", "grant-elevation",
                "--agent-id", "agent-alpha",
                "--approver", "operator-1",
                "--scope-glob", "config/staging/**",
                "--policy", str(pol),
                "--ledger", str(ledger),
                "--max-uses", "2",
                "--json",
            )
            self.assertEqual(rc, 0, grant)
            grant_ref = grant["grant_canonfs_ref"]

            with McpClient(root=ws, binary=T81_BIN) as client:
                bk = ws / ".t81_bk"
                bk.mkdir(exist_ok=True)
                # Uses 1 and 2 succeed and are counted in the CanonFS ledger
                for rev_num in (1, 2):
                    tx = client.tx_begin(
                        target_path=cfg, backup_dir=bk, agent_id="agent-alpha", isolated=True
                    )
                    self.assertTrue(tx["ok"], tx)
                    Path(tx["staging_path"]).write_text(f"rev: {rev_num}\n", encoding="utf-8")
                    res = client.call(
                        "t81.tx_commit",
                        {
                            "tx_id": tx["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "agent-alpha",
                            "elevation_grant_ref": grant_ref,
                            "ledger_dir": str(ledger),
                        },
                    )
                    self.assertTrue(res["ok"] and res["committed"], res)

                # Verify CLI and MCP preflight both report ERR_ELEVATION_BUDGET_EXHAUSTED
                rc_v, ver = _run_t81(
                    "receipt", "verify-elevation",
                    "--grant-ref", grant_ref,
                    "--policy", str(pol),
                    "--ledger", str(ledger),
                    "--json",
                )
                self.assertEqual(rc_v, 1)
                self.assertEqual(ver.get("code"), "ERR_ELEVATION_BUDGET_EXHAUSTED")

                pf = client.call(
                    "t81.policy_preflight",
                    {
                        "policy_path": str(pol),
                        "paths": ["config/staging/budget.yaml"],
                        "elevation_grant_ref": grant_ref,
                        "ledger_dir": str(ledger),
                        "agent_id": "agent-alpha",
                    },
                )
                self.assertFalse(pf["elevation_status"]["valid"])
                self.assertEqual(pf["elevation_status"]["code"], "ERR_ELEVATION_BUDGET_EXHAUSTED")
                self.assertEqual(pf["elevation_status"]["uses_consumed"], 2)
                self.assertEqual(pf["elevation_status"]["max_uses"], 2)
                self.assertEqual(pf["results"][0]["trit"], 0)

                # Use 3 fails closed (defers with zero workspace mutation)
                tx3 = client.tx_begin(
                    target_path=cfg, backup_dir=bk, agent_id="agent-alpha", isolated=True
                )
                self.assertTrue(tx3["ok"], tx3)
                Path(tx3["staging_path"]).write_text("rev: 3\n", encoding="utf-8")
                c3 = client.call(
                    "t81.tx_commit",
                    {
                        "tx_id": tx3["tx_id"],
                        "policy_path": str(pol),
                        "agent_id": "agent-alpha",
                        "elevation_grant_ref": grant_ref,
                        "ledger_dir": str(ledger),
                    },
                )
                self.assertFalse(c3["ok"] or c3["committed"])
                self.assertEqual(c3.get("trit"), 0)
                self.assertEqual(cfg.read_text(encoding="utf-8"), "rev: 2\n")


if __name__ == "__main__":
    unittest.main()
