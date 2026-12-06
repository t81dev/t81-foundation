#!/usr/bin/env python3
"""End-to-end 3-valued (+1 / 0 / -1) agent airlock + offline CI receipt bundle demo.

Demonstrates:
  1. Bootstrapping an airlock workspace with `t81 mcp init`
  2. Running an agent edit against a protected `.github/workflows/deploy.yml` via `t81.McpClient`
  3. Triggering a `trit=0` (Defer) CanonFS quarantine without mutating the live file
  4. Exporting a self-contained RFC-00D4 Ed25519 forensic bundle via `t81 receipt export`
  5. Verifying the bundle completely offline via `t81 receipt inspect --bundle`
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "sdk" / "python"))

import t81  # noqa: E402


def main() -> int:
    bin_path = t81.cli_path()
    with tempfile.TemporaryDirectory(prefix="t81_airlock_ci_") as tmp:
        ws = Path(tmp)
        subprocess.run([str(bin_path), "mcp", "init", "--root", str(ws), "--json"], check=True)

        wf_dir = ws / ".github" / "workflows"
        wf_dir.mkdir(parents=True)
        wf_file = wf_dir / "deploy.yml"
        wf_file.write_text("name: deploy\non: [push]\n", encoding="utf-8")

        with t81.McpClient(ws, binary=bin_path) as client:
            tx = client.tx_begin(
                target_path=wf_file,
                backup_dir=ws / ".bk",
                agent_id="ci-bot",
                isolated=True,
            )
            Path(tx["staging_path"]).write_text(
                "name: deploy\non: [push]\n# agent proposed change\n", encoding="utf-8"
            )
            commit = client.tx_commit(
                tx_id=tx["tx_id"],
                policy_path=ws / "axion_root.apl",
                agent_id="ci-bot",
            )
            assert commit["trit"] == 0 and commit["verdict"] == "Defer", commit
            assert wf_file.read_text(encoding="utf-8") == "name: deploy\non: [push]\n"

            boot = client.session_bootstrap(ws)
            insp = client.receipt_inspect()

        bundle_dir = ws / "forensic_bundle"
        subprocess.run(
            [
                str(bin_path),
                "receipt",
                "export",
                "--receipt",
                commit["receipt_canonfs_ref"],
                "--out",
                str(bundle_dir),
                "--ledger",
                str(ws / ".t81_receipt_ledger"),
                "--json",
            ],
            check=True,
        )
        verify = subprocess.run(
            [str(bin_path), "receipt", "inspect", "--bundle", str(bundle_dir), "--json"],
            capture_output=True,
            text=True,
            check=True,
        )
        vjson = json.loads(verify.stdout)
        assert vjson["ok"] and vjson["summary"]["verified_signatures"] == 1

        print(
            json.dumps(
                {
                    "verdict": commit["verdict"],
                    "trit": commit["trit"],
                    "pending_quarantines": boot["pending_quarantines"],
                    "ledger_verified_signatures": insp["summary"]["verified_signatures"],
                    "receipt_canonfs_ref": commit["receipt_canonfs_ref"],
                    "quarantine_canonfs_ref": commit["quarantine_canonfs_ref"],
                    "offline_bundle_ok": vjson["ok"],
                },
                indent=2,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
