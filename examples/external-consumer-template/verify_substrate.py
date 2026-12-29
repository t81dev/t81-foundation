"""Standalone contract check for external repositories depending on `t81`."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import t81


def main() -> int:
    here = Path(__file__).resolve().parent
    policy_path = here / "axion_root.apl"
    t81_bin = Path(os.environ.get("T81_BIN") or str(t81.cli_path()))

    # 1. Substrate self-test (`t81.doctor.v1`)
    doc = subprocess.run(
        [str(t81_bin), "env", "doctor", "--smoke", "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    if doc.returncode != 0:
        sys.stderr.write(f"doctor --smoke failed: {doc.stdout}\n{doc.stderr}\n")
        return 1
    doc_payload = json.loads(doc.stdout)
    assert doc_payload["schema"] == "t81.doctor.v1" and doc_payload["ok"]

    # 2. Classical-only envelope quarantines (trit=0, exit 2) under axion_root.apl
    env = t81.SignatureEnvelope.from_legacy_ed25519(
        payload_sha3_512="sha3-512:" + ("b" * 128),
        key_id="external-consumer-key",
        sig_b64="AAAA",
        ed25519_verified=True,
    ).to_dict()
    with tempfile.TemporaryDirectory() as td:
        env_path = Path(td) / "env.json"
        env_path.write_text(json.dumps(env), encoding="utf-8")
        ver = subprocess.run(
            [
                str(t81_bin),
                "receipt",
                "verify-envelope",
                "--envelope",
                str(env_path),
                "--policy",
                str(policy_path),
                "--json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if ver.returncode != 2:
            sys.stderr.write(f"expected exit 2 (quarantine), got {ver.returncode}: {ver.stdout}\n")
            return 1
        ver_payload = json.loads(ver.stdout)
        assert ver_payload["schema"] == "t81.sig-envelope-verify.v1"
        assert ver_payload["trit"] == 0
        assert ver_payload["policy_source"] == "axion_root.apl"

        # 3. Airlock hook eval: git push defers (exit 2, trit=0); hosts read JSON trit
        push = subprocess.run(
            [
                str(t81_bin),
                "hook",
                "eval",
                "--policy",
                str(policy_path),
                "--root",
                td,
                "--json",
            ],
            input=json.dumps({"tool_input": {"command": "git push origin main"}}),
            capture_output=True,
            text=True,
            check=False,
        )
        if push.returncode != 2:
            sys.stderr.write(f"expected hook exit 2, got {push.returncode}: {push.stdout}\n")
            return 1
        push_payload = json.loads(push.stdout)
        assert push_payload["schema"] == "t81.hook-eval.v1"
        assert push_payload["trit"] == 0
        assert push_payload["decision"] == "ask"

    print(
        json.dumps(
            {
                "ok": True,
                "t81_version": t81.__version__,
                "doctor_schema": doc_payload["schema"],
                "envelope_policy_mode": ver_payload["policy_mode"],
                "hook_push_decision": push_payload["decision"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
