"""Default-build and opt-in checks for the governed ONNX Runtime lane."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
T81_BIN = Path(os.environ.get("T81_BIN", str(REPO_ROOT / "build" / "t81"))).resolve()
FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "onnx_runtime_tiny"
MODEL_PATH = FIXTURE_DIR / "model.onnx"


def run_t81(args: list[str], **kwargs) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(T81_BIN), *args],
        capture_output=True,
        text=True,
        check=False,
        **kwargs,
    )


def sha3_512_prefixed(path: Path) -> str:
    digest = hashlib.sha3_512(path.read_bytes()).hexdigest()
    return f"sha3-512:{digest}"


def write_policy(path: Path, model_hash: str) -> None:
    path.write_text(
        "(policy\n"
        "  (tier 1)\n"
        f'  (allowed-tensor-hashes ["{model_hash}"])\n'
        ")\n",
        encoding="utf-8",
    )


class TestOnnxOptIn(unittest.TestCase):
    def setUp(self) -> None:
        if not T81_BIN.exists():
            self.skipTest(f"t81 binary not built at {T81_BIN}")

    def test_help_documents_policy_and_opt_in_flag(self) -> None:
        res = run_t81(["internal", "onnx-run", "--help"])
        self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
        text = res.stdout + res.stderr
        self.assertIn("t81 internal onnx-run", text)
        self.assertIn("--policy", text)
        self.assertIn("T81_ENABLE_ONNX_RUNTIME", text)
        self.assertIn("non-DCP", text)
        self.assertIn("zero-input smoke", text)

    def test_onnx_run_requires_policy(self) -> None:
        res = run_t81(["internal", "onnx-run", str(MODEL_PATH)])
        self.assertNotEqual(res.returncode, 0, (res.stdout, res.stderr))
        self.assertIn("--policy", res.stderr)

    def test_capabilities_available_only_when_runner_is_present(self) -> None:
        caps = run_t81(["ai", "backend", "capabilities"])
        self.assertEqual(caps.returncode, 0, (caps.stdout, caps.stderr))
        payload = json.loads(caps.stdout)
        backends = {item["backend_name"]: item for item in payload["backends"]}
        available = backends["onnx_runtime"]["available"]
        self.assertIsInstance(available, bool)
        self.assertEqual(backends["onnx_runtime"]["determinism_modes"], ["statistical_deterministic"])
        self.assertFalse(backends["onnx_runtime"]["strict_core_eligible"])

        with tempfile.TemporaryDirectory() as td:
            policy = Path(td) / "policy.apl"
            write_policy(policy, sha3_512_prefixed(MODEL_PATH))
            run = run_t81(
                ["internal", "onnx-run", str(MODEL_PATH), "--policy", str(policy)]
            )
            if available:
                self.assertEqual(run.returncode, 0, (run.stdout, run.stderr))
                receipt = json.loads(run.stdout)
                self.assertEqual(receipt["schema"], "t81.internal.onnx-run.v1")
                self.assertEqual(receipt["backend_name"], "onnx_runtime")
                self.assertEqual(receipt["reproducibility_class"], "statistical_deterministic")
                self.assertEqual(receipt["governance"], "governed_non_dcp")
                self.assertFalse(receipt["dcp"])
                self.assertEqual(receipt["model_hash"], sha3_512_prefixed(MODEL_PATH))
                self.assertEqual(receipt["policy_result"], "allowed")
                self.assertEqual(receipt["status"], "pass")
                self.assertEqual(receipt["execution_kind"], "zero_input_smoke")
                self.assertEqual(receipt["input_mode"], "zero_fill")
                self.assertIn("does not bind caller tensors", receipt["note"])
                self.assertTrue(receipt["outputs"])
                self.assertTrue(receipt["outputs"][0]["values_hash"].startswith("sha3-512:"))
                deny = Path(td) / "deny.apl"
                write_policy(deny, "sha3-512:" + ("00" * 64))
                denied = run_t81(
                    ["internal", "onnx-run", str(MODEL_PATH), "--policy", str(deny)]
                )
                self.assertNotEqual(denied.returncode, 0, (denied.stdout, denied.stderr))
                self.assertIn("policy denied", denied.stderr)
            else:
                self.assertNotEqual(run.returncode, 0, (run.stdout, run.stderr))
                self.assertIn("T81_ENABLE_ONNX_RUNTIME=ON", run.stderr)
                self.assertFalse(available)

    def test_model_import_v1_still_rejects_onnx(self) -> None:
        res = run_t81(["model", "import", str(MODEL_PATH), "--json"])
        self.assertNotEqual(res.returncode, 0, (res.stdout, res.stderr))
        combined = (res.stdout + res.stderr).lower()
        self.assertTrue(
            "safetensors" in combined or "gguf" in combined or "unsupported" in combined,
            combined,
        )


if __name__ == "__main__":
    unittest.main()
