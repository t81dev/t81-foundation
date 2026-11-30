#!/usr/bin/env python3
"""Run the packed 2-bit matvec probe on CPU, GPU, and the Neural Engine path.

The CPU and GPU lanes use the 2-bit encoding directly. The NPU lane unpacks
that encoding and runs the same product as a Core ML float16 matmul, because
the Neural Engine has no public 2-bit instruction. The report says whether the
planner placed that matmul on the Neural Engine.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PROBE = HERE / "packed_device_probe.mm"
NPU_MODEL = HERE / "npu_coreml.py"
NPU_RUNNER_SRC = HERE / "npu_runner.m"
BINARY = ROOT / "build" / "t81_packed_device_probe"
NPU_RUNNER = ROOT / "build" / "t81_npu_runner"
IO_BIN = ROOT / "build" / "packed_device_io.bin"
NPU_PACKAGE = ROOT / "build" / "packed_npu.mlpackage"
NPU_VENV = ROOT / "build" / "npu-venv"


def npu_inventory() -> dict:
    if platform.system() != "Darwin":
        return {
            "device_present": False,
            "executed": False,
            "reason": "This host is not macOS. T81 has no NPU kernel for the packed matvec on this platform.",
        }
    try:
        listing = subprocess.check_output(
            ["system_profiler", "SPDisplaysDataType", "SPHardwareDataType"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=20,
        )
    except (subprocess.SubprocessError, OSError) as exc:
        return {
            "device_present": None,
            "executed": False,
            "reason": f"Host inventory failed: {exc}",
        }
    chip = ""
    for line in listing.splitlines():
        if "Chip:" in line or "Chip" in line and ":" in line:
            chip = line.split(":", 1)[-1].strip()
            break
    apple_silicon = "Apple" in listing
    return {
        "device_present": apple_silicon,
        "chip": chip or None,
        "executed": False,
        "kernel": None,
        "reason": (
            "Apple Silicon includes a Neural Engine. The matmul kernel is attempted separately."
            if apple_silicon
            else "No Apple Silicon NPU inventory was found."
        ),
    }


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
        str(NPU_VENV / "bin" / "python"),
        shutil.which("python3.12"),
        "/opt/homebrew/opt/python@3.12/bin/python3.12",
    ]
    for candidate in candidates:
        if candidate and can_import_coreml(Path(candidate)):
            return Path(candidate)
    base = Path("/opt/homebrew/opt/python@3.12/bin/python3.12")
    if not base.is_file():
        return None
    NPU_VENV.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(base), "-m", "venv", str(NPU_VENV)], check=True)
    subprocess.run(
        [str(NPU_VENV / "bin" / "pip"), "install", "coremltools>=8"],
        check=True,
    )
    python = NPU_VENV / "bin" / "python"
    return python if can_import_coreml(python) else None


def build_npu_runner() -> None:
    compiler = shutil.which("clang")
    if compiler is None:
        raise SystemExit("clang is required to build the NPU runner")
    subprocess.run(
        [
            compiler,
            "-fobjc-arc",
            str(NPU_RUNNER_SRC),
            "-framework",
            "CoreML",
            "-framework",
            "Foundation",
            "-o",
            str(NPU_RUNNER),
        ],
        check=True,
    )


def run_npu() -> dict:
    inventory = npu_inventory()
    python = python_with_coreml()
    if python is None:
        inventory["executed"] = False
        inventory["reason"] = "Python 3.12 with coremltools is required to build the Neural Engine model."
        return inventory
    if not NPU_RUNNER.exists() or NPU_RUNNER_SRC.stat().st_mtime > NPU_RUNNER.stat().st_mtime:
        build_npu_runner()
    subprocess.run([str(python), str(NPU_MODEL), str(IO_BIN), str(NPU_PACKAGE)], check=True)
    raw = subprocess.check_output([str(NPU_RUNNER), str(NPU_PACKAGE), str(IO_BIN)], text=True)
    result = json.loads(raw)
    result["device_present"] = inventory.get("device_present")
    result["chip"] = inventory.get("chip")
    return result


def build() -> None:
    compiler = shutil.which("clang++")
    if compiler is None:
        raise SystemExit("clang++ is required to build the device probe")
    BINARY.parent.mkdir(parents=True, exist_ok=True)
    command = [
        compiler,
        "-std=c++17",
        "-O2",
        "-fobjc-arc",
        f"-I{ROOT / 'experiments' / 'packed_ternary_matvec'}",
        str(PROBE),
        "-framework",
        "Metal",
        "-framework",
        "Foundation",
        "-o",
        str(BINARY),
    ]
    subprocess.run(command, check=True)


def main() -> int:
    if platform.system() != "Darwin":
        report = {
            "schema": "t81.packed-ternary-device-probe.v1",
            "cpu": {"executed": False, "reason": "The Metal probe binary is built on macOS."},
            "gpu": {"available": False, "executed": False},
            "npu": npu_inventory(),
        }
        print(json.dumps(report, indent=2))
        return 0
    if not BINARY.exists() or PROBE.stat().st_mtime > BINARY.stat().st_mtime:
        build()
    raw = subprocess.check_output([str(BINARY), "--io-out", str(IO_BIN)], text=True)
    report = json.loads(raw)
    try:
        report["npu"] = run_npu()
    except subprocess.CalledProcessError as exc:
        failed = npu_inventory()
        failed["executed"] = False
        failed["reason"] = f"Neural Engine path failed: {exc}"
        report["npu"] = failed
    print(json.dumps(report, indent=2))
    cpu_ok = report["cpu"]["packed_matches_onthefly"] is True
    gpu = report["gpu"]
    gpu_ok = (not gpu["executed"]) or gpu["matches_cpu_onthefly"] is True
    npu_ok = report["npu"].get("matches_cpu_oracle", True) is not False
    return 0 if cpu_ok and gpu_ok and npu_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
