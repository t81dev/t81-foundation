#!/usr/bin/env python3
"""Oracle and report tests for the packed-ternary device probe.

Apple Metal, NEON, and Core ML paths are skipped when this process is not on
Darwin. The CPU oracle, mismatch exit, missing IO file, host record, and
planner expectations run here.
"""

from __future__ import annotations

import json
import math
import os
import platform
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PROBE_DIR = ROOT / "examples" / "research" / "packed-ternary-devices"
RECEIPT = ROOT / "archive" / "records" / "status-history" / "PACKED_TERNARY_APPLE_M2_DEVICE_PROBE_RECEIPT_TEMPLATE.md"
sys.path.insert(0, str(PROBE_DIR))

import cpu_oracle  # noqa: E402
import npu_coreml  # noqa: E402
import run_devices  # noqa: E402
import stack_report  # noqa: E402


def passing_report() -> dict:
    lane = {"executed": True, "matches_cpu_oracle": True, "max_abs_error": 0.0}
    return {
        "cpu": dict(lane, scalar_matches_cpu_oracle=True),
        "packed_scalar": dict(lane),
        "neon_packed": {"executed": False, "matches_cpu_oracle": None, "max_abs_error": None},
        "gpu": {"available": False, "executed": False, "matches_cpu_oracle": None, "max_abs_error": None},
        "npu": {"executed": False, "matches_cpu_oracle": None, "max_abs_error": None},
        "planner": {"required": False, "checked": False, "matches": None, "statement": "unchecked"},
    }


class CpuOracleTests(unittest.TestCase):
    def test_hand_product_matches_float64_oracle(self) -> None:
        trits = [1, 0, -1]
        scales = [cpu_oracle.f32(0.5)]
        activations = [cpu_oracle.f32(1.0), cpu_oracle.f32(2.0), cpu_oracle.f32(4.0)]
        oracle = cpu_oracle.cpu_oracle(trits, scales, activations, 3)
        self.assertEqual(oracle, [cpu_oracle.f32(-1.5)])
        packed = cpu_oracle.pack_ternary_2bit(trits)
        self.assertEqual(packed, bytes([0x31]))
        int8 = cpu_oracle.matvec_int8_f32(trits, scales, activations, 3)
        scalar = cpu_oracle.matvec_packed_scalar(packed, scales, activations, 3)
        self.assertLessEqual(cpu_oracle.max_abs_error(int8, oracle), cpu_oracle.ORACLE_ABS_TOLERANCE)
        self.assertLessEqual(cpu_oracle.max_abs_error(scalar, oracle), cpu_oracle.ORACLE_ABS_TOLERANCE)

    def test_generated_problem_is_deterministic_and_within_tolerance(self) -> None:
        first = cpu_oracle.generate_problem()
        second = cpu_oracle.generate_problem()
        self.assertEqual(first, second)
        trits, scales, activations = first
        oracle = cpu_oracle.cpu_oracle(trits, scales, activations, cpu_oracle.COLS)
        int8 = cpu_oracle.matvec_int8_f32(trits, scales, activations, cpu_oracle.COLS)
        packed = cpu_oracle.matvec_packed_scalar(
            cpu_oracle.pack_ternary_2bit(trits), scales, activations, cpu_oracle.COLS
        )
        for values in (int8, packed):
            compared = cpu_oracle.compared_lane(values, oracle)
            self.assertTrue(compared["matches_cpu_oracle"])
            self.assertLessEqual(compared["max_abs_error"], cpu_oracle.ORACLE_ABS_TOLERANCE)
            self.assertIsInstance(compared["max_abs_error"], float)

    def test_tolerance_boundary(self) -> None:
        at_limit = cpu_oracle.compared_lane([0.0], [cpu_oracle.ORACLE_ABS_TOLERANCE])
        self.assertTrue(at_limit["matches_cpu_oracle"])
        self.assertLessEqual(at_limit["max_abs_error"], cpu_oracle.ORACLE_ABS_TOLERANCE)
        over = cpu_oracle.compared_lane([0.0], [math.nextafter(cpu_oracle.ORACLE_ABS_TOLERANCE, 1.0)])
        self.assertFalse(over["matches_cpu_oracle"])
        self.assertGreater(over["max_abs_error"], cpu_oracle.ORACLE_ABS_TOLERANCE)

    def test_legacy_stub_without_an_oracle_fails(self) -> None:
        legacy = {
            "cpu": {"executed": False, "reason": "The Metal probe binary is built on macOS."},
            "gpu": {"available": False, "executed": False},
            "npu": {"executed": False},
        }
        failures = cpu_oracle.result_failures(legacy)
        self.assertTrue(failures)
        self.assertTrue(any("cpu" in item for item in failures))

    def test_mismatch_and_claimed_execution_fail(self) -> None:
        mismatch = passing_report()
        mismatch["gpu"] = {
            "available": True,
            "executed": True,
            "matches_cpu_oracle": False,
            "max_abs_error": 0.05,
        }
        self.assertTrue(any("gpu" in item for item in cpu_oracle.result_failures(mismatch)))

        missing_error = passing_report()
        missing_error["npu"] = {"executed": True, "matches_cpu_oracle": True}
        self.assertTrue(any("max abs error" in item for item in cpu_oracle.result_failures(missing_error)))

        claimed = passing_report()
        claimed["neon_packed"] = {
            "executed": False,
            "claimed": True,
            "matches_cpu_oracle": None,
            "max_abs_error": None,
        }
        self.assertTrue(any("claimed" in item for item in cpu_oracle.result_failures(claimed)))

        metal_idle = passing_report()
        metal_idle["gpu"] = {
            "available": True,
            "executed": False,
            "matches_cpu_oracle": None,
            "max_abs_error": None,
        }
        self.assertTrue(any("Metal" in item for item in cpu_oracle.result_failures(metal_idle)))

    def test_planner_expectations_are_checked_not_assumed(self) -> None:
        expectations = [
            (item["rows"], item["cols"], item["batch"], item["expected_device"])
            for item in cpu_oracle.PLANNER_EXPECTATIONS
        ]
        self.assertEqual(
            expectations,
            [(64, 256, 1, "cpu"), (1024, 1024, 1, "cpu"), (4096, 4096, 16, "neural_engine")],
        )
        unchecked = cpu_oracle.check_planner_assignments(None, required=False)
        self.assertFalse(unchecked["checked"])
        self.assertIsNone(unchecked["matches"])
        self.assertIn("not assumed", unchecked["statement"])
        for shape in ("64x256", "1024x1024", "4096x4096"):
            self.assertIn(shape, unchecked["statement"])
        self.assertIn("batch-16", unchecked["statement"])
        self.assertIn("neural_engine", unchecked["statement"])

        observed = [
            {"rows": 64, "cols": 256, "batch": 1, "preferred_device": "cpu"},
            {"rows": 1024, "cols": 1024, "batch": 1, "preferred_device": "cpu"},
            {"rows": 4096, "cols": 4096, "batch": 16, "preferred_device": "neural_engine"},
        ]
        matched = cpu_oracle.check_planner_assignments(observed, required=True)
        self.assertTrue(matched["checked"])
        self.assertTrue(matched["matches"])

        observed[2]["preferred_device"] = "cpu"
        missed = cpu_oracle.check_planner_assignments(observed, required=True)
        self.assertTrue(missed["checked"])
        self.assertFalse(missed["matches"])
        self.assertIn("do not match", missed["statement"])
        report = passing_report()
        report["planner"] = missed
        self.assertTrue(any("planner" in item.lower() for item in cpu_oracle.result_failures(report)))

    def test_execution_model_constants_match_the_neural_engine_expectation(self) -> None:
        runner = (PROBE_DIR / "npu_runner.m").read_text(encoding="utf-8")
        expectation = cpu_oracle.PLANNER_EXPECTATIONS[2]
        self.assertEqual(npu_coreml.NPU_DIM, expectation["rows"])
        self.assertEqual(expectation["rows"], expectation["cols"])
        self.assertEqual(npu_coreml.NPU_BATCH, expectation["batch"])
        self.assertIn(f"kNpuDim = {expectation['rows']}", runner)
        self.assertIn(f"kNpuBatch = {expectation['batch']}", runner)
        self.assertIn("2e-2", runner)

    def test_host_record_comes_from_the_platform(self) -> None:
        host = cpu_oracle.host_record()
        self.assertEqual(host["system"], platform.system())
        self.assertEqual(host["machine"], platform.machine())
        self.assertNotIn("on this M2", host["description"])
        self.assertIn(platform.system(), host["description"])
        self.assertIn(platform.machine(), host["description"])
        if platform.system() != "Darwin":
            self.assertIsNone(host["chip"])
            self.assertEqual(host["description"], f"{platform.system()} {platform.machine()}")
        tools = cpu_oracle.tool_versions(False)
        self.assertEqual(tools["python"], platform.python_version())
        self.assertIn("coremltools", tools)
        self.assertIs(tools["metal_available"], False)
        sha = cpu_oracle.git_sha()
        if sha is not None:
            self.assertRegex(sha, r"^[0-9a-f]{40}$")

    def test_output_file_round_trip(self) -> None:
        rows = 2
        blob = struct.pack("<III", cpu_oracle.OUTPUTS_MAGIC, rows, cpu_oracle.OUTPUT_INT8_VALID)
        blob += struct.pack("<2f", 1.0, 2.0)
        blob += struct.pack("<2f", 3.0, 4.0)
        blob += struct.pack("<2f", 0.0, 0.0)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "outputs.bin"
            path.write_bytes(blob)
            parsed = cpu_oracle.read_outputs(path)
        self.assertEqual(parsed["rows"], 2)
        self.assertEqual(parsed["int8"], [cpu_oracle.f32(1.0), cpu_oracle.f32(2.0)])
        self.assertEqual(parsed["flags"] & cpu_oracle.OUTPUT_NEON_KERNEL, 0)

    def test_repo_root_contains_the_matvec_header(self) -> None:
        header = cpu_oracle.repo_root() / "research" / "experiments" / "packed_ternary_matvec" / "matvec_experiment.hpp"
        self.assertTrue(header.is_file())


class ReportTests(unittest.TestCase):
    def test_missing_io_bin_is_a_clear_error(self) -> None:
        missing = Path(tempfile.gettempdir()) / "t81-missing-probe" / "packed_device_io.bin"
        self.assertFalse(missing.exists())
        message = stack_report.missing_io_message(missing)
        self.assertIn("missing", message)
        self.assertIn("packed_device_io.bin", message)
        self.assertNotIn("Traceback", message)
        with self.assertRaises(SystemExit) as caught:
            stack_report.require_io_bin(missing)
        self.assertIsInstance(caught.exception.code, str)
        self.assertIn("missing", caught.exception.code)

        with tempfile.TemporaryDirectory() as tmp:
            short = Path(tmp) / "packed_device_io.bin"
            short.write_bytes(b"\x00\x00")
            with self.assertRaises(SystemExit) as caught_short:
                stack_report.load_encoding(short)
            self.assertIn("could not be read", str(caught_short.exception.code))
            self.assertNotIn("Traceback", str(caught_short.exception.code))

    def test_stack_report_source_does_not_hardcode_the_m2_host(self) -> None:
        text = Path(stack_report.__file__).read_text(encoding="utf-8")
        self.assertNotIn("on this M2", text)

    def test_stack_report_states_planner_expectations_and_host(self) -> None:
        device = passing_report()
        device["host"] = cpu_oracle.host_record()
        device["git_sha"] = "a" * 40
        device["tools"] = cpu_oracle.tool_versions(False)
        device["planner"] = cpu_oracle.check_planner_assignments(None, required=False)
        facts = {
            "shape": [64, 256],
            "zero_trits": 1,
            "sparsity": 0.25,
            "packed_bytes": 4096,
            "int8_bytes": 16384,
            "storage_ratio": 0.25,
        }
        report = stack_report.build_report(device, facts)
        encoded = json.dumps(report)
        self.assertNotIn("on this M2", encoded)
        self.assertEqual(report["host"]["description"], device["host"]["description"])
        self.assertEqual(report["git_sha"], "a" * 40)
        self.assertEqual(report["tools"]["python"], platform.python_version())
        self.assertIn("coremltools", report["tools"])
        self.assertIs(report["tools"]["metal_available"], False)
        self.assertIn("64x256", report["planner"]["statement"])
        self.assertIn("1024x1024", report["planner"]["statement"])
        self.assertIn("4096x4096", report["planner"]["statement"])
        self.assertIn("batch-16", report["planner"]["statement"])
        self.assertIn(device["host"]["description"], report["layers"][0]["evidence"])

    def _run(self, script: Path, env: dict) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(script)], text=True, capture_output=True, env=env)

    def test_cli_runs_the_cpu_oracle_and_skips_apple_backends(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = os.environ.copy()
            env["T81_PACKED_DEVICE_BUILD"] = tmp
            completed = self._run(PROBE_DIR / "run_devices.py", env)
            self.assertNotIn("Traceback", completed.stderr)
            report = json.loads(completed.stdout)
            if platform.system() != "Darwin":
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertEqual(report["failures"], [])
                self.assertTrue(report["cpu_oracle"]["executed"])
                self.assertTrue(report["cpu"]["executed"])
                self.assertTrue(report["cpu"]["matches_cpu_oracle"])
                self.assertLessEqual(report["cpu"]["max_abs_error"], 2e-2)
                self.assertTrue(report["packed_scalar"]["matches_cpu_oracle"])
                self.assertLessEqual(report["packed_scalar"]["max_abs_error"], 2e-2)
                self.assertFalse(report["gpu"]["available"])
                self.assertFalse(report["gpu"]["executed"])
                self.assertIsNone(report["gpu"]["matches_cpu_oracle"])
                self.assertFalse(report["neon_packed"]["executed"])
                self.assertIsNone(report["neon_packed"]["matches_cpu_oracle"])
                self.assertFalse(report["npu"]["executed"])
                self.assertIsNone(report["npu"]["matches_cpu_oracle"])
                self.assertFalse(report["planner"]["checked"])
                self.assertIn("not assumed", report["planner"]["statement"])
                self.assertIs(report["tools"]["metal_available"], False)
                self.assertTrue((Path(tmp) / "packed_device_io.bin").is_file())
            self.assertEqual(report["host"]["system"], platform.system())
            self.assertEqual(report["host"]["machine"], platform.machine())
            self.assertNotIn("on this M2", completed.stdout)
            self.assertEqual(report["tools"]["python"], platform.python_version())
            self.assertIn("coremltools", report["tools"])
            self.assertIn("metal_available", report["tools"])
            self.assertIn("git_sha", report)

    def test_stack_report_cli_and_missing_probe_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = os.environ.copy()
            env["T81_PACKED_DEVICE_BUILD"] = tmp
            if platform.system() != "Darwin":
                completed = self._run(PROBE_DIR / "stack_report.py", env)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertNotIn("Traceback", completed.stderr)
                report = json.loads(completed.stdout)
                self.assertEqual(report["failures"], [])
                self.assertIn(platform.system(), report["host"]["description"])
                self.assertNotIn("on this M2", completed.stdout)
                self.assertIn("64x256", report["planner"]["statement"])
                self.assertIn("4096x4096", report["planner"]["statement"])
                self.assertEqual(report["tools"]["python"], platform.python_version())
                self.assertIn("git_sha", report)
                self.assertIn("coremltools", report["tools"])
                self.assertIn("metal_available", report["tools"])

            stub_dir = Path(tmp) / "empty"
            stub_dir.mkdir()
            stub = Path(tmp) / "stub_probe.py"
            stub.write_text(
                "import json\n"
                "print(json.dumps({'cpu': {'executed': False}, 'gpu': {}, 'npu': {}}))\n"
            )
            missing_env = os.environ.copy()
            missing_env["T81_PACKED_DEVICE_BUILD"] = str(stub_dir)
            missing_env["T81_PACKED_DEVICE_PROBE"] = str(stub)
            missing = self._run(PROBE_DIR / "stack_report.py", missing_env)
            self.assertNotEqual(missing.returncode, 0)
            self.assertNotIn("Traceback", missing.stderr)
            self.assertNotIn("Traceback", missing.stdout)
            self.assertIn("missing", (missing.stderr + missing.stdout).lower())
            self.assertIn("packed_device_io.bin", missing.stderr + missing.stdout)

    @unittest.skipUnless(platform.system() == "Darwin", "Metal, NEON, and Core ML run on macOS")
    def test_native_apple_probe_matches_cpu_oracle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = os.environ.copy()
            env["T81_PACKED_DEVICE_BUILD"] = tmp
            completed = self._run(PROBE_DIR / "run_devices.py", env)
            self.assertNotIn("Traceback", completed.stderr)
            report = json.loads(completed.stdout)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(report["failures"], [])
            self.assertTrue(report["cpu"]["matches_cpu_oracle"])
            self.assertLessEqual(report["cpu"]["max_abs_error"], 2e-2)
            for name in ("neon_packed", "gpu", "npu"):
                lane = report[name]
                if lane.get("executed") is True:
                    self.assertTrue(lane["matches_cpu_oracle"])
                    self.assertLessEqual(lane["max_abs_error"], 2e-2)
                else:
                    self.assertIsNone(lane["matches_cpu_oracle"])


class ReceiptTemplateTests(unittest.TestCase):
    def test_template_keeps_the_probe_boundary(self) -> None:
        text = RECEIPT.read_text(encoding="utf-8")
        self.assertIn("Apple M2", text)
        self.assertIn("device probe", text.lower())
        self.assertIn("T81-AIOPT-001 M2", text)
        self.assertIn("EXECUTION_BLOCKED", text)
        self.assertIn("17.15", text)
        self.assertIn("12.91", text)
        self.assertIn("does not replace", text.lower())
        self.assertIn("SCG-08 Gate 2", text)
        self.assertIn("does not authorize", text.lower())
        self.assertIn("64×256", text)
        self.assertIn("1024×1024", text)
        self.assertIn("4096×4096", text)
        self.assertIn("batch-16", text.replace(" ", ""))
        self.assertNotIn("/workspace", text)
        for path in PROBE_DIR.iterdir():
            if path.suffix in {".py", ".m", ".mm", ".md"}:
                self.assertNotIn("/workspace", path.read_text(encoding="utf-8"), path.name)


if __name__ == "__main__":
    unittest.main()
