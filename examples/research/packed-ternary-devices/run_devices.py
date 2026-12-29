#!/usr/bin/env python3
"""Run the packed 2-bit matvec on CPU and, when present, Metal and the Neural Engine.

Every lane that produces values is compared with the portable float64 CPU oracle.
The process exits nonzero when a comparison misses the 2e-2 tolerance, or when a
lane is marked executed without a comparison. Metal, NEON, and Core ML are
skipped on hosts that do not have them. A skip is not recorded as a run.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import cpu_oracle


HERE = Path(__file__).resolve().parent
PROBE = HERE / "packed_device_probe.mm"
HEADER = cpu_oracle.repo_root() / "research" / "experiments" / "packed_ternary_matvec" / "matvec_experiment.hpp"
NPU_MODEL = HERE / "npu_coreml.py"
NPU_RUNNER_SRC = HERE / "npu_runner.m"


def binary_path() -> Path:
    return cpu_oracle.build_dir() / "t81_packed_device_probe"


def npu_runner_path() -> Path:
    return cpu_oracle.build_dir() / "t81_npu_runner"


def npu_venv_python() -> Path:
    return cpu_oracle.build_dir() / "npu-venv" / "bin" / "python"


def _tail(text: str, limit: int = 800) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return text[-limit:]


def _run_keep_stdout_clean(command: list[str], **kwargs) -> subprocess.CompletedProcess[str]:
    """Run a helper without polluting stdout (reserved for the final JSON report)."""
    kwargs.setdefault("stdout", sys.stderr)
    kwargs.setdefault("stderr", sys.stderr)
    return subprocess.run(command, **kwargs)


def can_import_coreml(python: Path) -> bool:
    if not python.is_file():
        return False
    probe = subprocess.run(
        [str(python), "-c", "import coremltools"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return probe.returncode == 0


def python_with_coreml() -> Path | None:
    candidates = [
        os.environ.get("T81_NPU_PYTHON"),
        str(npu_venv_python()),
        shutil.which("python3.12"),
        "/opt/homebrew/opt/python@3.12/bin/python3.12",
    ]
    for candidate in candidates:
        if candidate and can_import_coreml(Path(candidate)):
            return Path(candidate)
    base = Path("/opt/homebrew/opt/python@3.12/bin/python3.12")
    if not base.is_file():
        return None
    venv = npu_venv_python().parent.parent
    venv.parent.mkdir(parents=True, exist_ok=True)
    _run_keep_stdout_clean([str(base), "-m", "venv", str(venv)], check=True)
    _run_keep_stdout_clean([str(venv / "bin" / "pip"), "install", "coremltools>=8"], check=True)
    python = venv / "bin" / "python"
    return python if can_import_coreml(python) else None


def build_probe() -> None:
    compiler = shutil.which("clang++")
    if compiler is None:
        raise SystemExit("clang++ is required to build the device probe")
    binary = binary_path()
    binary.parent.mkdir(parents=True, exist_ok=True)
    _run_keep_stdout_clean(
        [
            compiler,
            "-std=c++17",
            "-O2",
            "-fobjc-arc",
            f"-I{HEADER.parent}",
            str(PROBE),
            "-framework",
            "Metal",
            "-framework",
            "Foundation",
            "-o",
            str(binary),
        ],
        check=True,
    )


def ensure_probe() -> None:
    binary = binary_path()
    sources = [PROBE, HEADER]
    if binary.exists() and all(binary.stat().st_mtime >= source.stat().st_mtime for source in sources):
        return
    build_probe()


def build_npu_runner() -> None:
    compiler = shutil.which("clang")
    if compiler is None:
        raise SystemExit("clang is required to build the NPU runner")
    binary = npu_runner_path()
    binary.parent.mkdir(parents=True, exist_ok=True)
    _run_keep_stdout_clean(
        [
            compiler,
            "-fobjc-arc",
            str(NPU_RUNNER_SRC),
            "-framework",
            "CoreML",
            "-framework",
            "Foundation",
            "-o",
            str(binary),
        ],
        check=True,
    )


def ensure_npu_runner() -> None:
    binary = npu_runner_path()
    if binary.exists() and binary.stat().st_mtime >= NPU_RUNNER_SRC.stat().st_mtime:
        return
    build_npu_runner()


def run_native(problem: Path, io_bin: Path, outputs: Path) -> dict:
    try:
        ensure_probe()
    except (subprocess.CalledProcessError, OSError, SystemExit) as exc:
        message = exc.code if isinstance(exc, SystemExit) and isinstance(exc.code, str) else str(exc)
        return {"error": f"macOS device probe failed to build: {_tail(str(message))}"}
    completed = subprocess.run(
        [
            str(binary_path()),
            "--io-in",
            str(problem),
            "--io-out",
            str(io_bin),
            "--outputs-out",
            str(outputs),
        ],
        text=True,
        capture_output=True,
    )
    if not outputs.is_file():
        return {
            "error": (
                "macOS device probe did not write packed_device_outputs.bin"
                + (f": {_tail(completed.stderr)}" if completed.stderr.strip() else "")
            )
        }
    try:
        parsed = json.loads(completed.stdout) if completed.stdout.strip() else {}
    except json.JSONDecodeError as exc:
        parsed = {"json_error": str(exc)}
    try:
        parsed["outputs"] = cpu_oracle.read_outputs(outputs)
    except (OSError, ValueError, struct.error) as exc:
        return {"error": f"macOS device probe output file could not be read: {exc}"}
    parsed["returncode"] = completed.returncode
    return parsed


def apply_native(report: dict, native: dict, oracle: list[float], scalar_cpu: dict) -> None:
    if native.get("error"):
        report["native_probe_error"] = native["error"]
        return
    outputs = native["outputs"]
    flags = int(outputs["flags"])
    neon = bool(flags & cpu_oracle.OUTPUT_NEON_KERNEL)
    cpu_json = native.get("cpu") if isinstance(native.get("cpu"), dict) else {}
    if flags & cpu_oracle.OUTPUT_INT8_VALID:
        report["cpu"] = cpu_oracle.compared_lane(
            outputs["int8"],
            oracle,
            backend="int8_neon" if neon else "int8_native",
            scalar_matches_cpu_oracle=scalar_cpu["matches_cpu_oracle"],
            scalar_max_abs_error=scalar_cpu["max_abs_error"],
            int8_neon_median_us=cpu_json.get("int8_neon_median_us"),
            int8_neon_gflops=cpu_json.get("int8_neon_gflops"),
            measurement=cpu_json.get("measurement", "in-process kernel"),
        )
    else:
        report["cpu"]["claimed"] = True
        report["cpu"]["executed"] = False
    if neon and flags & cpu_oracle.OUTPUT_PACKED_VALID:
        report["neon_packed"] = cpu_oracle.compared_lane(
            outputs["packed"],
            oracle,
            backend="neon_2bit",
            packed_2bit_neon_median_us=cpu_json.get("packed_2bit_neon_median_us"),
            packed_2bit_neon_gflops=cpu_json.get("packed_2bit_neon_gflops"),
            measurement="in-process NEON kernel median",
        )
    elif flags & cpu_oracle.OUTPUT_PACKED_VALID:
        fallback = cpu_oracle.compared_lane(outputs["packed"], oracle)
        report["packed_scalar"]["native_fallback_matches_cpu_oracle"] = fallback["matches_cpu_oracle"]
        report["packed_scalar"]["native_fallback_max_abs_error"] = fallback["max_abs_error"]
        report["neon_packed"] = cpu_oracle.skipped_lane(
            "This build's packed kernel is the scalar fallback, not NEON.",
            backend=None,
        )
    gpu_json = native.get("gpu") if isinstance(native.get("gpu"), dict) else {}
    available = gpu_json.get("available") is True
    executed = bool(flags & cpu_oracle.OUTPUT_GPU_EXECUTED)
    if executed:
        report["gpu"] = cpu_oracle.compared_lane(
            outputs["gpu"],
            oracle,
            backend="metal",
            available=True,
            dispatch_wait_median_us=gpu_json.get("dispatch_wait_median_us"),
            dispatch_wait_gflops=gpu_json.get("dispatch_wait_gflops"),
            measurement="command buffer commit plus waitUntilCompleted",
        )
    elif available:
        report["gpu"] = cpu_oracle.skipped_lane(
            gpu_json.get("detail") or "Metal is available but the GPU kernel did not produce an output.",
            backend="metal",
            available=True,
        )
    else:
        report["gpu"] = cpu_oracle.skipped_lane(
            gpu_json.get("detail") or "No Metal device is available.",
            backend="metal",
            available=False,
        )
    if gpu_json.get("executed") is True and not executed:
        report["gpu"]["claimed"] = True
        report["gpu"]["executed"] = False
    report["tools"]["metal_available"] = report["gpu"].get("available") is True


def run_json(command: list[str]) -> tuple[dict | None, subprocess.CompletedProcess[str]]:
    completed = subprocess.run(command, text=True, capture_output=True)
    text = completed.stdout.strip()
    if not text.startswith("{"):
        return None, completed
    try:
        return json.loads(text), completed
    except json.JSONDecodeError:
        return None, completed


def apply_npu(report: dict, oracle: list[float], python: Path, io_bin: Path) -> dict | None:
    package = cpu_oracle.build_dir() / "packed_npu.mlpackage"
    try:
        ensure_npu_runner()
        _run_keep_stdout_clean([str(python), str(NPU_MODEL), str(io_bin), str(package)], check=True)
    except (subprocess.CalledProcessError, OSError) as exc:
        report["npu"] = cpu_oracle.skipped_lane(
            f"Neural Engine model was not built: {_tail(str(exc))}",
            device_present=True,
            preferred_device=None,
        )
        report["npu"]["claimed"] = True
        return None
    parsed, completed = run_json([str(npu_runner_path()), str(package), str(io_bin)])
    if parsed is None:
        report["npu"] = cpu_oracle.skipped_lane(
            _tail(completed.stderr) or f"Neural Engine runner exited {completed.returncode} without JSON",
            device_present=True,
            preferred_device=None,
        )
        if completed.returncode == 0:
            report["npu"]["claimed"] = True
        return None
    slice_values = parsed.get("slice")
    if isinstance(slice_values, list):
        compared = cpu_oracle.compared_lane(slice_values, oracle)
        parsed["matches_cpu_oracle"] = compared["matches_cpu_oracle"]
        parsed["max_abs_error"] = compared["max_abs_error"]
        parsed["tolerance"] = cpu_oracle.ORACLE_ABS_TOLERANCE
        parsed["executed"] = parsed.get("preferred_device") == "neural_engine"
    else:
        parsed["matches_cpu_oracle"] = None
        parsed["max_abs_error"] = None
        parsed["executed"] = False
        if parsed.get("prediction_ran") is True:
            parsed["claimed"] = True
    parsed["device_present"] = True
    parsed["chip"] = report["host"].get("chip")
    report["npu"] = parsed
    if parsed.get("preferred_device"):
        shape = cpu_oracle.PLANNER_EXPECTATIONS[2]
        return {
            "rows": shape["rows"],
            "cols": shape["cols"],
            "batch": shape["batch"],
            "preferred_device": parsed["preferred_device"],
            "operations": parsed.get("operations"),
        }
    return None


def query_planner_shape(python: Path, rows: int, cols: int, batch: int) -> dict:
    package = cpu_oracle.build_dir() / f"planner_{rows}x{cols}_b{batch}.mlpackage"
    _run_keep_stdout_clean(
        [str(python), str(NPU_MODEL), "--planner", str(rows), str(cols), str(batch), str(package)],
        check=True,
    )
    parsed, completed = run_json([str(npu_runner_path()), "--plan-only", str(package)])
    if parsed is None:
        raise RuntimeError(_tail(completed.stderr) or f"planner probe exited {completed.returncode}")
    return {
        "rows": rows,
        "cols": cols,
        "batch": batch,
        "preferred_device": parsed.get("preferred_device"),
        "operations": parsed.get("operations"),
    }


def apply_planner(report: dict, python: Path | None, execution_observation: dict | None) -> None:
    if python is None:
        report["planner"] = cpu_oracle.check_planner_assignments(None, required=False)
        return
    observed: list[dict] = []
    try:
        for item in cpu_oracle.PLANNER_EXPECTATIONS[:2]:
            observed.append(query_planner_shape(python, item["rows"], item["cols"], item["batch"]))
        if execution_observation is None:
            last = cpu_oracle.PLANNER_EXPECTATIONS[2]
            observed.append(query_planner_shape(python, last["rows"], last["cols"], last["batch"]))
        else:
            observed.append(execution_observation)
    except (subprocess.CalledProcessError, OSError, RuntimeError) as exc:
        report["planner"] = cpu_oracle.check_planner_assignments(None, required=True)
        report["planner"]["error"] = _tail(str(exc))
        report["planner"]["statement"] = (
            "Planner expectations were not checked because the Core ML plan query failed, "
            "and they are not assumed: "
            + report["planner"]["statement"].split(": ", 1)[-1]
        )
        return
    report["planner"] = cpu_oracle.check_planner_assignments(observed, required=True)


def build_report() -> dict:
    directory = cpu_oracle.build_dir()
    directory.mkdir(parents=True, exist_ok=True)
    trits, scales, activations = cpu_oracle.generate_problem()
    oracle = cpu_oracle.cpu_oracle(trits, scales, activations, cpu_oracle.COLS)
    problem = directory / "packed_device_problem.bin"
    io_bin = directory / "packed_device_io.bin"
    outputs = directory / "packed_device_outputs.bin"
    cpu_oracle.write_problem(problem, trits, scales, activations)
    cpu_oracle.write_io_bin(io_bin, trits, scales, activations, oracle)
    int8 = cpu_oracle.matvec_int8_f32(trits, scales, activations, cpu_oracle.COLS)
    packed = cpu_oracle.matvec_packed_scalar(
        cpu_oracle.pack_ternary_2bit(trits), scales, activations, cpu_oracle.COLS
    )
    host = cpu_oracle.host_record()
    metal_known: bool | None = False if platform.system() != "Darwin" else None
    report = {
        "schema": "t81.packed-ternary-device-probe.v1",
        "shape": {"m": cpu_oracle.ROWS, "k": cpu_oracle.COLS},
        "tolerance": cpu_oracle.ORACLE_ABS_TOLERANCE,
        "claim_boundary": cpu_oracle.CLAIM_BOUNDARY,
        "host": host,
        "git_sha": cpu_oracle.git_sha(),
        "tools": cpu_oracle.tool_versions(metal_known),
        "cpu_oracle": {
            "executed": True,
            "kernel": "float64_logical_trits",
            "tolerance": cpu_oracle.ORACLE_ABS_TOLERANCE,
        },
        "cpu": cpu_oracle.compared_lane(
            int8,
            oracle,
            backend="int8_scalar",
            measurement="python float32 scalar, not a device timing",
        ),
        "packed_scalar": cpu_oracle.compared_lane(
            packed,
            oracle,
            backend="scalar_2bit",
            note="Portable 2-bit scalar. This is not the NEON kernel.",
        ),
        "neon_packed": cpu_oracle.skipped_lane("NEON packed kernel runs on Apple arm64 only.", backend=None),
        "gpu": cpu_oracle.skipped_lane(
            "Metal is not available on this host.",
            backend="metal",
            available=False,
        ),
        "npu": cpu_oracle.skipped_lane(
            "This host is not running the Core ML Neural Engine path.",
            device_present=False,
            preferred_device=None,
        ),
    }
    # The scalar lane is the cross-check of itself when no native kernel replaces it.
    report["cpu"]["scalar_matches_cpu_oracle"] = report["cpu"]["matches_cpu_oracle"]
    report["cpu"]["scalar_max_abs_error"] = report["cpu"]["max_abs_error"]
    if platform.system() == "Darwin":
        scalar_cpu = {
            "matches_cpu_oracle": report["cpu"]["matches_cpu_oracle"],
            "max_abs_error": report["cpu"]["max_abs_error"],
        }
        native = run_native(problem, io_bin, outputs)
        try:
            apply_native(report, native, oracle, scalar_cpu)
        except (OSError, ValueError, struct.error) as exc:
            report["native_probe_error"] = f"device outputs could not be compared to the CPU oracle: {exc}"
        coreml = python_with_coreml()
        observation = None
        if coreml is not None:
            observation = apply_npu(report, oracle, coreml, io_bin)
        apply_planner(report, coreml, observation)
    else:
        report["planner"] = cpu_oracle.check_planner_assignments(None, required=False)
    return report


def main() -> int:
    report = build_report()
    failures = cpu_oracle.result_failures(report)
    report["failures"] = failures
    json.dump(report, sys.stdout, indent=2)
    sys.stdout.write("\n")
    if failures:
        print("packed device probe failed:", file=sys.stderr)
        for item in failures:
            print(f"- {item}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
