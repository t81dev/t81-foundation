"""End-to-end tests for `t81 env doctor --smoke` and `examples/agent-airlock-kit`."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
T81_BIN = Path(os.environ.get("T81_BIN", str(REPO_ROOT / "build" / "t81")))
KIT_DIR = REPO_ROOT / "examples" / "agent-airlock-kit"


class TestDoctorSmokeAndAirlockKit(unittest.TestCase):
    def setUp(self) -> None:
        if not T81_BIN.exists():
            self.skipTest(f"t81 binary not built at {T81_BIN}")

    def test_doctor_smoke_json_and_text(self) -> None:
        res = subprocess.run(
            [str(T81_BIN), "env", "doctor", "--smoke", "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
        payload = json.loads(res.stdout)
        self.assertEqual(payload["schema"], "t81.doctor.v1")
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["scope"], "smoke")
        by_id = {c["id"]: c for c in payload["checks"]}
        for check_id in (
            "smoke_vm_determinism",
            "smoke_canonfs_roundtrip",
            "smoke_axion_policy_and_cmd_guard",
            "smoke_ed25519_receipt_seal",
        ):
            self.assertIn(check_id, by_id)
            self.assertTrue(by_id[check_id]["ok"], by_id[check_id])

    def test_agent_airlock_kit_configs_and_live_policy(self) -> None:
        # 1. Verify starter JSON configs are valid JSON with expected keys
        claude_cfg = json.loads((KIT_DIR / "claude-code-settings.json").read_text(encoding="utf-8"))
        self.assertIn("PreToolUse", claude_cfg["hooks"])
        mcp_cfg = json.loads((KIT_DIR / "mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(mcp_cfg["mcpServers"]["t81"]["command"], "t81")
        self.assertEqual(mcp_cfg["mcpServers"]["t81"]["env"]["T81_MCP_COMPACT"], "1")

        # 2. Validate starter axion_root.apl via `t81 policy validate`
        kit_pol = KIT_DIR / "axion_root.apl"
        val = subprocess.run(
            [str(T81_BIN), "policy", "validate", str(kit_pol), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(val.returncode, 0, (val.stdout, val.stderr))

        # 3. Exercise starter axion_root.apl live via `t81 hook eval`
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            cases = [
                ({"tool_input": {"file_path": "src/main.py"}}, 0),
                ({"tool_input": {"file_path": "config/prod.yaml"}}, 2),
                ({"tool_input": {"file_path": "secrets/api.key"}}, 2),
                ({"tool_input": {"file_path": "axion_root.apl"}}, 2),
                ({"tool_input": {"command": "pytest -q"}}, 0),
                ({"tool_input": {"command": "git push origin main"}}, 2),
                ({"tool_input": {"command": "pytest && rm -rf /"}}, 2),
            ]
            for inp, expected_rc in cases:
                r = subprocess.run(
                    [str(T81_BIN), "hook", "eval", "--policy", str(kit_pol), "--root", str(ws), "--json"],
                    input=json.dumps(inp),
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(r.returncode, expected_rc, (inp, r.returncode, r.stdout))


if __name__ == "__main__":
    unittest.main()
