"""Default-off and opt-in llama.cpp backend dispatch checks."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
T81_BIN = Path(os.environ.get("T81_BIN", str(REPO_ROOT / "build" / "t81"))).resolve()
UNAVAILABLE_REASON = "preferred_gguf_runtime_unavailable_in_this_build"


def run_t81(args: list[str], **kwargs) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(T81_BIN), *args],
        capture_output=True,
        text=True,
        check=False,
        **kwargs,
    )


def llama_available() -> bool:
    res = run_t81(["ai", "backend", "capabilities"])
    if res.returncode != 0:
        raise AssertionError((res.stdout, res.stderr))
    payload = json.loads(res.stdout)
    backends = {item["backend_name"]: item for item in payload["backends"]}
    return bool(backends["llama.cpp"]["available"])


class TestLlamaOptIn(unittest.TestCase):
    def setUp(self) -> None:
        if not T81_BIN.exists():
            self.skipTest(f"t81 binary not built at {T81_BIN}")

    def test_capabilities_match_llama_run_availability(self) -> None:
        available = llama_available()
        probe = run_t81(["internal", "llama-run"])
        unavailable = "unavailable in this build" in (probe.stderr + probe.stdout)
        self.assertEqual(available, not unavailable)

    def test_inference_fails_closed_without_llama_adapter(self) -> None:
        if llama_available():
            self.skipTest("llama.cpp adapter is present in this build")
        with tempfile.TemporaryDirectory() as td:
            model = Path(td) / "local.gguf"
            model.write_bytes(b"GGUF-not-a-real-model")
            res = run_t81(
                [
                    "ai",
                    "inference",
                    "run",
                    "--model",
                    "local-gguf",
                    "--model-file",
                    str(model),
                    "--mode",
                    "reproducible_nondeterministic",
                    "--prompt",
                    "hello",
                ]
            )
            self.assertNotEqual(res.returncode, 0, (res.stdout, res.stderr))
            self.assertIn(UNAVAILABLE_REASON, res.stderr)
            self.assertNotIn("synthetic_payload", res.stdout)

    def test_fixed_tasks_stay_on_reference_vm(self) -> None:
        res = run_t81(
            [
                "ai",
                "task",
                "answer-fixed",
                "--model",
                "fixed",
                "--model-file",
                str(REPO_ROOT / "archive/legacy/model_artifacts/dummy.gguf"),
                "--mode",
                "reproducible_nondeterministic",
                "--input",
                "hello",
                "--policy",
                str(REPO_ROOT / "tests/fixtures/llama_cpp_repro/policy.apl"),
            ]
        )
        self.assertNotEqual(res.returncode, 0, (res.stdout, res.stderr))
        self.assertIn("requires --mode strict_deterministic", res.stderr)

    def test_deny_happens_before_llama_load(self) -> None:
        if not llama_available():
            self.skipTest("llama.cpp adapter is not present in this build")
        with tempfile.TemporaryDirectory() as td:
            model = Path(td) / "unapproved.gguf"
            model.write_bytes(b"GGUF-not-a-real-model")
            policy = Path(td) / "deny.apl"
            policy.write_text(
                '(policy\n  (tier 1)\n  (allowed-tensor-hashes ["sha3-512:0"]))\n',
                encoding="utf-8",
            )
            llama = run_t81(
                [
                    "internal",
                    "llama-run",
                    str(model),
                    "hello",
                    "--policy",
                    str(policy),
                    "--max-tokens",
                    "1",
                ]
            )
            combined = llama.stdout + llama.stderr
            self.assertNotEqual(llama.returncode, 0, combined)
            self.assertIn("policy denied inference", combined)
            self.assertIn("policy_violation hash=sha3-512:", combined)
            self.assertNotIn("llama_model_load_from_file failed", combined)
            infer = run_t81(
                [
                    "ai",
                    "inference",
                    "run",
                    "--model",
                    "unapproved",
                    "--model-file",
                    str(model),
                    "--mode",
                    "reproducible_nondeterministic",
                    "--prompt",
                    "hello",
                    "--policy",
                    str(policy),
                    "--max-tokens",
                    "1",
                ]
            )
            infer_combined = infer.stdout + infer.stderr
            self.assertNotEqual(infer.returncode, 0, infer_combined)
            self.assertIn("policy denied inference", infer_combined)
            self.assertNotIn("llama_model_load_from_file failed", infer_combined)

    def test_llama_inference_dispatches_when_adapter_present(self) -> None:
        if not llama_available():
            self.skipTest("llama.cpp adapter is not present in this build")
        model = Path(
            os.environ.get(
                "T81_LLAMA_MODEL",
                str(REPO_ROOT / "tests/fixtures/llama_cpp_repro/model.gguf"),
            )
        )
        if not model.exists():
            self.skipTest(f"local GGUF not present at {model}")
        probe = subprocess.run(
            [
                "python3",
                str(REPO_ROOT / "scripts/ci/llama_model_hash.py"),
                "--t81-bin",
                str(T81_BIN),
                str(model),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(probe.returncode, 0, (probe.stdout, probe.stderr))
        model_hash = probe.stdout.strip()
        with tempfile.TemporaryDirectory() as td:
            policy = Path(td) / "policy.apl"
            policy.write_text(
                "(policy\n  (tier 1)\n"
                f'  (allowed-tensor-hashes ["{model_hash}"]))\n',
                encoding="utf-8",
            )
            llama = run_t81(
                [
                    "internal",
                    "llama-run",
                    str(model),
                    "hello",
                    "--policy",
                    str(policy),
                    "--max-tokens",
                    "4",
                    "--seed",
                    "0",
                ]
            )
            self.assertEqual(llama.returncode, 0, (llama.stdout, llama.stderr))
            infer = run_t81(
                [
                    "ai",
                    "inference",
                    "run",
                    "--model",
                    "local-gguf",
                    "--model-file",
                    str(model),
                    "--mode",
                    "reproducible_nondeterministic",
                    "--prompt",
                    "hello",
                    "--policy",
                    str(policy),
                    "--max-tokens",
                    "4",
                    "--seed",
                    "0",
                ]
            )
            self.assertEqual(infer.returncode, 0, (infer.stdout, infer.stderr))
            payload = json.loads(infer.stdout)
            self.assertEqual(payload["selected_backend"], "llama.cpp")
            self.assertEqual(payload["execution_kind"], "governed_llama_cpp")
            self.assertNotEqual(payload.get("execution_kind"), "synthetic_payload")
            self.assertEqual(payload["dcp_classification"], "governed_non_dcp")
            self.assertTrue(payload["generated_token_ids"])


if __name__ == "__main__":
    unittest.main()
