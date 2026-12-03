#!/usr/bin/env python3
"""Portable CPU oracle for the packed 2-bit matvec device probe.

The oracle is a float64 matvec of the logical trits, then a float32 store.
CPU, packed scalar, NEON, Metal, and Neural Engine results are compared to
that vector. A lane matches only when its max abs error is <= 2e-2.
"""

from __future__ import annotations

import os
import platform
import struct
import subprocess
from pathlib import Path


ORACLE_ABS_TOLERANCE = 2e-2
ROWS = 64
COLS = 256
SEED = 12345

# Core ML planner expectations for this probe. These are checks, not facts
# the report may assume from the host name. The execution model is the last row.
PLANNER_EXPECTATIONS = (
    {"rows": 64, "cols": 256, "batch": 1, "expected_device": "cpu"},
    {"rows": 1024, "cols": 1024, "batch": 1, "expected_device": "cpu"},
    {"rows": 4096, "cols": 4096, "batch": 16, "expected_device": "neural_engine"},
)

OUTPUTS_MAGIC = 0x31503250  # little-endian bytes P, 2, O, 1
OUTPUT_INT8_VALID = 1
OUTPUT_PACKED_VALID = 2
OUTPUT_NEON_KERNEL = 4
OUTPUT_GPU_EXECUTED = 8

CLAIM_BOUNDARY = (
    "Apple M2 packed-ternary device probe. Cache-resident local measurement. "
    "Does not replace the frozen Xeon AVX2 result of 17.15 versus 12.91 GFLOP/s. "
    "Does not authorize SCG-08 Gate 2. Does not execute T81-AIOPT-001 M2, which stays EXECUTION_BLOCKED."
)


def repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def build_dir() -> Path:
    override = os.environ.get("T81_PACKED_DEVICE_BUILD")
    if override:
        return Path(override)
    return repo_root() / "build"


def f32(value: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def canonicalize(
    trits: list[int], scales: list[float], activations: list[float]
) -> tuple[list[int], list[float], list[float]]:
    return (
        [int(trit) for trit in trits],
        [f32(scale) for scale in scales],
        [f32(value) for value in activations],
    )


def generate_problem(
    rows: int = ROWS, cols: int = COLS, seed: int = SEED
) -> tuple[list[int], list[float], list[float]]:
    """Deterministic problem. Python's Random, not C++ mt19937.

    The device probe reads the values this function writes, so the oracle and
    the kernels share one input file.
    """
    import random

    rng = random.Random(seed)
    trits = [rng.randint(-1, 1) for _ in range(rows * cols)]
    scales = [0.05 + (index % 10) * 0.01 for index in range(rows)]
    activations = [rng.uniform(-1.0, 1.0) for _ in range(cols)]
    return canonicalize(trits, scales, activations)


def cpu_oracle(trits: list[int], scales: list[float], activations: list[float], cols: int) -> list[float]:
    """Float64 logical-trit matvec, stored as float32. This is the CPU oracle."""
    rows = len(scales)
    if len(trits) != rows * cols or len(activations) != cols:
        raise ValueError("oracle input shape does not match the scales and activations")
    result = []
    for row in range(rows):
        acc = 0.0
        base = row * cols
        for col in range(cols):
            acc += float(trits[base + col]) * float(activations[col])
        result.append(f32(acc * float(scales[row])))
    return result


def matvec_int8_f32(trits: list[int], scales: list[float], activations: list[float], cols: int) -> list[float]:
    rows = len(scales)
    result = []
    for row in range(rows):
        acc = f32(0.0)
        base = row * cols
        scale = f32(scales[row])
        for col in range(cols):
            acc = f32(acc + f32(f32(float(trits[base + col])) * f32(activations[col])))
        result.append(f32(acc * scale))
    return result


def pack_ternary_2bit(trits: list[int]) -> bytes:
    packed = bytearray((len(trits) + 3) // 4)
    for index, trit in enumerate(trits):
        if trit == 1:
            code = 0x01
        elif trit == -1:
            code = 0x03
        else:
            code = 0x00
        packed[index // 4] |= code << ((index % 4) * 2)
    return bytes(packed)


def matvec_packed_scalar(
    packed: bytes, scales: list[float], activations: list[float], cols: int
) -> list[float]:
    rows = len(scales)
    result = []
    for row in range(rows):
        acc = f32(0.0)
        scale = f32(scales[row])
        base = row * cols
        for col in range(cols):
            index = base + col
            code = (packed[index // 4] >> ((index % 4) * 2)) & 0x03
            if code == 0x01:
                acc = f32(acc + f32(activations[col]))
            elif code == 0x03:
                acc = f32(acc - f32(activations[col]))
        result.append(f32(acc * scale))
    return result


def max_abs_error(got: list[float], reference: list[float]) -> float:
    if not got or len(got) != len(reference):
        raise ValueError("device result length does not match the CPU oracle")
    return max(abs(float(left) - float(right)) for left, right in zip(got, reference))


def compared_lane(values: list[float], oracle: list[float], **extra: object) -> dict:
    error = max_abs_error(values, oracle)
    lane = {
        "executed": True,
        "matches_cpu_oracle": error <= ORACLE_ABS_TOLERANCE,
        "max_abs_error": error,
        "tolerance": ORACLE_ABS_TOLERANCE,
    }
    lane.update(extra)
    return lane


def skipped_lane(reason: str, **extra: object) -> dict:
    lane = {
        "executed": False,
        "matches_cpu_oracle": None,
        "max_abs_error": None,
        "tolerance": ORACLE_ABS_TOLERANCE,
        "reason": reason,
    }
    lane.update(extra)
    return lane


def write_problem(path: Path, trits: list[int], scales: list[float], activations: list[float]) -> None:
    rows = len(scales)
    cols = len(activations)
    blob = struct.pack("<II", rows, cols)
    blob += struct.pack(f"<{rows * cols}b", *trits)
    blob += struct.pack(f"<{rows}f", *scales)
    blob += struct.pack(f"<{cols}f", *activations)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(blob)


def write_io_bin(
    path: Path,
    trits: list[int],
    scales: list[float],
    activations: list[float],
    oracle: list[float],
) -> None:
    rows = len(scales)
    cols = len(activations)
    weight = [f32(float(trits[row * cols + col]) * float(scales[row])) for row in range(rows) for col in range(cols)]
    blob = struct.pack("<II", rows, cols)
    blob += struct.pack(f"<{len(weight)}f", *weight)
    blob += struct.pack(f"<{cols}f", *activations)
    blob += struct.pack(f"<{rows}f", *oracle)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(blob)


def read_outputs(path: Path) -> dict:
    blob = path.read_bytes()
    if len(blob) < 12:
        raise ValueError(f"{path} is too short to be a device output file")
    magic, rows, flags = struct.unpack_from("<III", blob)
    if magic != OUTPUTS_MAGIC:
        raise ValueError(f"{path} is not a packed device output file")
    need = 12 + 3 * rows * 4
    if len(blob) < need:
        raise ValueError(f"{path} does not contain three output vectors of length {rows}")
    offset = 12

    def take() -> list[float]:
        nonlocal offset
        values = list(struct.unpack_from(f"<{rows}f", blob, offset))
        offset += 4 * rows
        return values

    return {
        "rows": rows,
        "flags": flags,
        "int8": take(),
        "packed": take(),
        "gpu": take(),
    }


def _expectation_phrase(item: dict, observed: str | None = None) -> str:
    shape = f"{item['rows']}x{item['cols']} batch-{item['batch']}"
    if observed is None:
        return f"{shape} on {item['expected_device']}"
    return f"{shape} preferred {observed} (expected {item['expected_device']})"


def check_planner_assignments(observed: list[dict] | None, *, required: bool) -> dict:
    """State the three planner expectations and compare them when a plan was read."""
    expectations = [dict(item) for item in PLANNER_EXPECTATIONS]
    unchecked = (
        "Planner expectations are unchecked on this host and are not assumed: "
        + "; ".join(_expectation_phrase(item) for item in expectations)
        + "."
    )
    if not observed:
        return {
            "expectations": expectations,
            "observed": None,
            "checked": False,
            "matches": None,
            "required": required,
            "statement": unchecked,
        }
    checks = []
    all_match = True
    for item in expectations:
        found = next(
            (
                entry
                for entry in observed
                if entry.get("rows") == item["rows"]
                and entry.get("cols") == item["cols"]
                and entry.get("batch") == item["batch"]
            ),
            None,
        )
        preferred = None if found is None else found.get("preferred_device")
        matches = preferred == item["expected_device"]
        all_match = all_match and matches
        checks.append({**item, "observed_device": preferred, "matches": matches})
    statement = (
        "Planner assignments match the expectations: "
        if all_match
        else "Planner assignments do not match the expectations: "
    )
    statement += "; ".join(_expectation_phrase(item, item["observed_device"]) for item in checks) + "."
    return {
        "expectations": expectations,
        "observed": checks,
        "checked": True,
        "matches": all_match,
        "required": required,
        "statement": statement,
    }


def result_failures(report: dict) -> list[str]:
    """Exit reasons. A missing comparison is a failure when a lane claims it ran."""
    failures = []
    if report.get("native_probe_error"):
        failures.append(str(report["native_probe_error"]))
    for name in ("cpu", "packed_scalar", "neon_packed", "gpu", "npu"):
        entry = report.get(name)
        if not isinstance(entry, dict):
            if name in ("cpu", "packed_scalar"):
                failures.append(f"{name} result is missing, so it was not compared to the CPU oracle")
            continue
        executed = entry.get("executed") is True
        claimed = entry.get("claimed") is True
        matches = entry.get("matches_cpu_oracle")
        error = entry.get("max_abs_error")
        if claimed and not executed:
            failures.append(f"{name} was claimed as executed but did not run")
        if executed:
            if matches is not True:
                failures.append(f"{name} executed but does not match the CPU oracle")
            if isinstance(error, bool) or not isinstance(error, (int, float)):
                failures.append(f"{name} executed without a max abs error")
            elif float(error) > ORACLE_ABS_TOLERANCE:
                failures.append(f"{name} max abs error {error} exceeds {ORACLE_ABS_TOLERANCE}")
        elif matches is False or (
            not isinstance(error, bool) and isinstance(error, (int, float)) and float(error) > ORACLE_ABS_TOLERANCE
        ):
            failures.append(f"{name} result does not match the CPU oracle")
        if name == "gpu" and entry.get("available") is True and not executed:
            failures.append("Metal is available but the GPU lane did not execute")
        if name in ("cpu", "packed_scalar") and not executed:
            failures.append(f"{name} did not execute, so the CPU oracle comparison did not run")
        for key, label in (
            ("scalar_matches_cpu_oracle", "scalar cross-check"),
            ("native_fallback_matches_cpu_oracle", "native packed fallback"),
        ):
            if key in entry and entry.get(key) is not True:
                failures.append(f"{name} {label} does not match the CPU oracle")
    planner = report.get("planner")
    if isinstance(planner, dict):
        if planner.get("required") is True and planner.get("checked") is not True:
            failures.append("Core ML is available but the planner assignments were not checked")
        elif planner.get("checked") is True and planner.get("matches") is not True:
            failures.append("Core ML planner assignments do not match the stated expectations")
    elif report.get("cpu", {}).get("executed") is True:
        failures.append("planner expectations were not recorded")
    return failures


def git_sha(root: Path | None = None) -> str | None:
    try:
        output = subprocess.check_output(
            ["git", "-C", str(root or repo_root()), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=10,
        )
    except (subprocess.SubprocessError, OSError):
        return None
    sha = output.strip()
    return sha or None


def darwin_chip() -> str | None:
    if platform.system() != "Darwin":
        return None
    try:
        brand = subprocess.check_output(
            ["sysctl", "-n", "machdep.cpu.brand_string"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=5,
        ).strip()
    except (subprocess.SubprocessError, OSError):
        brand = ""
    if brand and brand.lower() != "apple processor":
        return brand
    try:
        listing = subprocess.check_output(
            ["system_profiler", "SPHardwareDataType"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=20,
        )
    except (subprocess.SubprocessError, OSError):
        return None
    for line in listing.splitlines():
        if "Chip:" in line:
            chip = line.split(":", 1)[1].strip()
            return chip or None
    return None


def host_record() -> dict:
    system = platform.system()
    machine = platform.machine()
    chip = darwin_chip()
    description = f"{system} {machine} ({chip})" if chip else f"{system} {machine}"
    return {
        "system": system,
        "machine": machine,
        "chip": chip,
        "description": description,
    }


def coremltools_version() -> str | None:
    try:
        import importlib

        module = importlib.import_module("coremltools")
    except Exception:
        return None
    version = getattr(module, "__version__", None)
    return str(version) if version else None


def tool_versions(metal_available: bool | None) -> dict:
    return {
        "python": platform.python_version(),
        "coremltools": coremltools_version(),
        "metal_available": metal_available,
    }
