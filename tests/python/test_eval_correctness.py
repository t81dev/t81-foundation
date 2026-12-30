"""Regression tests for evaluation-found CLI correctness defects."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
T81_BIN = Path(os.environ.get("T81_BIN", str(REPO_ROOT / "build" / "t81"))).resolve()


def run_t81(args: list[str], **kwargs) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(T81_BIN), *args],
        capture_output=True,
        text=True,
        check=False,
        **kwargs,
    )


class TestEvalCorrectness(unittest.TestCase):
    def setUp(self) -> None:
        if not T81_BIN.exists():
            self.skipTest(f"t81 binary not built at {T81_BIN}")

    def test_canonfs_fsck_fails_on_missing_store(self) -> None:
        missing = Path(tempfile.gettempdir()) / "t81-missing-canonfs-eval"
        res = run_t81(["canonfs", "fsck", "--json", "--canonfs-root", str(missing)])
        self.assertNotEqual(res.returncode, 0, res.stdout)
        payload = json.loads(res.stdout)
        self.assertFalse(payload["ok"])
        self.assertTrue(any("missing" in err.lower() for err in payload["errors"]))

    def test_canonfs_gc_keeps_snapshotted_objects(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "store"
            src = Path(td) / "hello.txt"
            src.write_text("hello canonfs\n", encoding="utf-8")
            put = run_t81(["canonfs", "put-file", str(src), "--canonfs-root", str(root)])
            self.assertEqual(put.returncode, 0, (put.stdout, put.stderr))
            snap = run_t81(["canonfs", "snapshot", "--canonfs-root", str(root), "--json"])
            self.assertEqual(snap.returncode, 0, (snap.stdout, snap.stderr))
            gc = run_t81(["canonfs", "gc", "--dry-run", "--json", "--canonfs-root", str(root)])
            self.assertEqual(gc.returncode, 0, (gc.stdout, gc.stderr))
            payload = json.loads(gc.stdout)
            self.assertEqual(payload.get("removed", payload.get("would_remove", 0)), 0)

    def test_trace_canonicalize_honors_output_flag(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            src = REPO_ROOT / "tests" / "fixtures" / "canonical_traces" / "01_bigint_add.trace"
            dst = Path(td) / "out.trace"
            res = run_t81(["trace", "canonicalize", str(src), "-o", str(dst)])
            self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
            self.assertTrue(dst.exists(), "trace canonicalize ignored -o")
            self.assertIn("PC=", dst.read_text(encoding="utf-8"))

    def test_policy_test_accepts_ternary_model_hash_dialect(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            policy = Path(td) / "model.apl"
            digest = "sha3-512:" + ("ab" * 64)
            policy.write_text(
                f'(policy (tier 1) (allowed-ternary-model-hashes ["{digest}"]))\n',
                encoding="utf-8",
            )
            res = run_t81(["policy", "test", str(policy), "--model-hash", digest, "--json"])
            self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
            payload = json.loads(res.stdout)
            self.assertTrue(payload["ok"])

    def test_env_paths_honors_canonfs_root_env(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            env = dict(os.environ)
            env["T81_CANONFS_ROOT"] = td
            res = run_t81(["env", "paths", "--json"], cwd="/tmp", env=env)
            self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
            payload = json.loads(res.stdout)
            self.assertEqual(Path(payload["canonfs_root"]).resolve(), Path(td).resolve())

    def test_env_doctor_honors_canonfs_root_env(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            env = dict(os.environ)
            env["T81_CANONFS_ROOT"] = td
            res = run_t81(["env", "doctor", "canonfs", "--json"], cwd="/tmp", env=env)
            payload = json.loads(res.stdout)
            present = next(check for check in payload["checks"] if check["id"] == "canonfs_root_present")
            self.assertIn(td, present["detail"])

    def test_ai_quantize_accepts_input_flag(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "ints.txt"
            src.write_text("1 2 3\n", encoding="utf-8")
            res = run_t81(["ai", "quantize", "--input", str(src)])
            self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
            self.assertTrue((Path(str(src) + ".t81q")).exists())

    def test_ai_run_labels_synthetic_stub(self) -> None:
        res = run_t81(["ai", "run", "--model", "deadbeef"])
        self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
        self.assertIn("synthetic", res.stdout.lower())

    def test_policy_test_human_output_keeps_status_valid(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            policy = Path(td) / "model.apl"
            digest = "sha3-512:" + ("cd" * 64)
            policy.write_text(
                f'(policy (tier 1) (allowed-tensor-hashes ["{digest}"]))\n',
                encoding="utf-8",
            )
            res = run_t81(["policy", "test", str(policy), "--model-hash", digest])
            self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
            self.assertIn("Status: VALID", res.stdout)

    def test_sidecar_admits_hash_against_current_policy_test(self) -> None:
        sidecar = REPO_ROOT / "examples" / "research" / "agent-receipt-sidecar" / "t81_receipt_sidecar.py"
        with tempfile.TemporaryDirectory() as td:
            policy = Path(td) / "model.apl"
            digest = "sha3-512:" + ("ef" * 64)
            policy.write_text(
                f'(policy (tier 1) (allowed-tensor-hashes ["{digest}"]))\n',
                encoding="utf-8",
            )
            proc = subprocess.run(
                [
                    os.environ.get("PYTHON", "python3"),
                    "-c",
                    (
                        "import importlib.util, sys\n"
                        f"spec = importlib.util.spec_from_file_location('sidecar', {str(sidecar)!r})\n"
                        "mod = importlib.util.module_from_spec(spec)\n"
                        "spec.loader.exec_module(mod)\n"
                        f"ok = mod.test_model_hash_with_t81({str(T81_BIN)!r}, __import__('pathlib').Path({str(policy)!r}), {digest!r})\n"
                        "sys.exit(0 if ok else 1)\n"
                    ),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, (proc.stdout, proc.stderr))

    def test_artifact_write_record_rejects_invalid_canonfs_refs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "bad.json"
            res = run_t81(
                [
                    "artifact",
                    "write-record",
                    "--schema",
                    "t81.ai.task.assess-fixed.host-action-record.v1",
                    "--out",
                    str(out),
                    "--field",
                    "decision=ALLOW",
                    "--field",
                    "reason_code=GREETING_PAIR",
                    "--field",
                    "selected_action=write_allow_marker",
                    "--field",
                    "selected_path=actions/allow.marker",
                    "--field",
                    "action_ref=sha3-256:1111111111111111111111111111111111111111111111111111111111111111",
                    "--field",
                    "source_result_ref=sha3-256:2222222222222222222222222222222222222222222222222222222222222222",
                    "--field",
                    "source_provenance_ref=sha3-256:3333333333333333333333333333333333333333333333333333333333333333",
                    "--field",
                    "termination_reason=single_step_max_score",
                ]
            )
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertFalse(out.exists())

    def test_ai_benchmark_run_does_not_emit_canned_measurements(self) -> None:
        model = REPO_ROOT / "models" / "tiny-random-llama-exported.safetensors"
        if not model.exists():
            self.skipTest("demo model fixture missing")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "bench.json"
            res = run_t81(
                [
                    "ai",
                    "benchmark",
                    "run",
                    "--model",
                    "tiny",
                    "--model-file",
                    str(model),
                    "--out",
                    str(out),
                ]
            )
            self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["measurement"], "unmeasured")
            self.assertIsNone(payload["latency_ms"])
            self.assertIsNone(payload["throughput_tokens_per_sec"])
            self.assertNotEqual(payload.get("latency_ms"), 1.9)
            self.assertNotEqual(payload.get("throughput_tokens_per_sec"), 520)

    def test_ai_policy_test_deny_exits_nonzero(self) -> None:
        model = REPO_ROOT / "models" / "tiny-random-llama-exported.safetensors"
        if not model.exists():
            self.skipTest("demo model fixture missing")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "deny.json"
            res = run_t81(
                [
                    "ai",
                    "policy",
                    "test",
                    "--event-type",
                    "unknown_event",
                    "--model-file",
                    str(model),
                    "--out",
                    str(out),
                ]
            )
            self.assertNotEqual(res.returncode, 0, res.stdout)
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["decision"], "deny")

    def test_ai_workflow_replay_rejects_invalid_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            artifact = Path(td) / "garbage.json"
            artifact.write_text("{}\n", encoding="utf-8")
            res = run_t81(["ai", "workflow", "replay", str(artifact)])
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertNotIn("Status: pass", res.stdout)

    def test_ai_quantization_inspect_labels_scaffold(self) -> None:
        model = REPO_ROOT / "models" / "tiny-random-llama-exported.safetensors"
        if not model.exists():
            self.skipTest("demo model fixture missing")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "quant.json"
            res = run_t81(
                [
                    "ai",
                    "quantization",
                    "inspect",
                    "--model",
                    "tiny",
                    "--model-file",
                    str(model),
                    "--out",
                    str(out),
                ]
            )
            self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["execution_kind"], "scaffold")
            self.assertEqual(payload["status"], "scaffold")
            self.assertIn("does not analyze", payload["note"])
            self.assertIsInstance(payload["backend_available"], bool)

    def test_ai_backend_select_reports_llama_availability(self) -> None:
        res = run_t81(
            [
                "ai",
                "backend",
                "select",
                "--format",
                "t81_canonical",
                "--mode",
                "reproducible_nondeterministic",
            ]
        )
        self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
        payload = json.loads(res.stdout)
        self.assertEqual(payload["selected_backend"], "llama.cpp")
        self.assertIsInstance(payload["backend_available"], bool)
        if not payload["backend_available"]:
            self.assertEqual(payload["support_state"], "unavailable")

    def test_ai_backend_capabilities_reports_build_availability(self) -> None:
        res = run_t81(["ai", "backend", "capabilities"])
        self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
        payload = json.loads(res.stdout)
        backends = {item["backend_name"]: item for item in payload["backends"]}
        self.assertTrue(backends["t81_reference_vm"]["available"])
        self.assertIsInstance(backends["llama.cpp"]["available"], bool)
        self.assertIsInstance(backends["onnx_runtime"]["available"], bool)
        self.assertIn("available", payload["note"])

    def test_ai_workflow_run_does_not_emit_canned_pass_steps(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "workflow.json"
            res = run_t81(["ai", "workflow", "run", "smoke", "--seed", "0", "--out", str(out)])
            self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["execution_kind"], "scaffold")
            self.assertEqual(payload["status"], "scaffold")
            self.assertEqual(payload["policy_decision"], "not_evaluated")
            self.assertTrue(payload["steps"])
            self.assertTrue(all(step["status"] == "unexecuted" for step in payload["steps"]))
            replay = run_t81(["ai", "workflow", "replay", str(out)])
            self.assertEqual(replay.returncode, 0, (replay.stdout, replay.stderr))
            self.assertIn("Status: scaffold", replay.stdout)
            report = run_t81(["ai", "workflow", "report", str(out)])
            self.assertEqual(report.returncode, 0, (report.stdout, report.stderr))
            self.assertIn("status: `scaffold`", report.stdout)

    def test_ai_observability_trace_labels_scaffold(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "trace.json"
            res = run_t81(["ai", "observability", "trace", str(out)])
            self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["execution_kind"], "scaffold")
            self.assertIn("does not observe", payload["note"])

    def test_help_lists_artifact_receipt_and_hook(self) -> None:
        top = run_t81(["--help"])
        self.assertEqual(top.returncode, 0, top.stderr)
        self.assertIn("artifact", top.stdout)
        more = run_t81(["help"])
        self.assertEqual(more.returncode, 0, more.stderr)
        self.assertIn("t81 help artifact", more.stdout)
        self.assertIn("t81 help receipt", more.stdout)
        self.assertIn("t81 help hook", more.stdout)


if __name__ == "__main__":
    unittest.main()
