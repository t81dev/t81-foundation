#!/usr/bin/env python3
"""Map the poster stack onto this host and run only the layers that exist.

The poster draws a binary board, a hybrid encoding, a {-1, 0, +1} substrate,
then five cognitive tiers. This report runs the device probe and checks the
bottom of that drawing against the CPU oracle. Tiers 4 and 5 stay unrun:
Horizon D Plane 2 is a design target, and this probe does not add an executive
or meta-cognitive system.
"""

from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
from pathlib import Path

import cpu_oracle


HERE = Path(__file__).resolve().parent


def io_bin() -> Path:
    return cpu_oracle.build_dir() / "packed_device_io.bin"


def missing_io_message(path: Path) -> str:
    return (
        f"packed device report cannot read {path}: the file is missing. "
        "run_devices.py writes this CPU-oracle IO file before device lanes are compared. "
        "The report stops here instead of continuing without that input."
    )


def require_io_bin(path: Path) -> None:
    if not path.is_file():
        raise SystemExit(missing_io_message(path))


def read_weight(path: Path) -> tuple[int, int, list[float]]:
    blob = path.read_bytes()
    if len(blob) < 8:
        raise ValueError(f"{path} does not contain a shape header")
    rows, cols = struct.unpack_from("<II", blob)
    count = rows * cols
    need = 8 + 4 * count
    if len(blob) < need:
        raise ValueError(f"{path} does not contain a {rows}x{cols} weight matrix")
    weight = list(struct.unpack_from(f"<{count}f", blob, 8))
    return rows, cols, weight


def encoding_facts(path: Path) -> dict:
    rows, cols, weight = read_weight(path)
    zeros = sum(1 for value in weight if value == 0.0)
    total = rows * cols
    if total == 0:
        raise ValueError(f"{path} has an empty weight matrix")
    packed_bytes = (total + 3) // 4
    int8_bytes = total
    return {
        "shape": [rows, cols],
        "zero_trits": zeros,
        "sparsity": zeros / total,
        "packed_bytes": packed_bytes,
        "int8_bytes": int8_bytes,
        "storage_ratio": packed_bytes / int8_bytes,
        "note": "Four trits per byte versus one int8 per trit. This is the encoding width, not a new compression study.",
    }


def load_encoding(path: Path) -> dict:
    require_io_bin(path)
    try:
        return encoding_facts(path)
    except (OSError, ValueError, struct.error) as exc:
        raise SystemExit(f"packed device IO file {path} could not be read: {exc}") from None


def probe_command() -> list[str]:
    override = os.environ.get("T81_PACKED_DEVICE_PROBE")
    script = Path(override) if override else HERE / "run_devices.py"
    return [sys.executable, str(script)]


def run_probe() -> tuple[dict, int]:
    completed = subprocess.run(probe_command(), text=True, capture_output=True, env=os.environ.copy())
    stdout = completed.stdout.strip()
    if not stdout:
        detail = completed.stderr.strip() or f"exit {completed.returncode}"
        raise SystemExit(f"packed device probe produced no JSON. {detail}")
    try:
        device = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"packed device probe did not return JSON: {exc}") from None
    if not isinstance(device, dict):
        raise SystemExit("packed device probe JSON was not an object")
    return device, completed.returncode


def _executed_names(device: dict) -> list[str]:
    labels = (
        ("cpu", "CPU"),
        ("packed_scalar", "packed scalar"),
        ("neon_packed", "NEON packed"),
        ("gpu", "Metal"),
        ("npu", "Core ML Neural Engine"),
    )
    return [label for key, label in labels if isinstance(device.get(key), dict) and device[key].get("executed") is True]


def build_report(device: dict, facts: dict) -> dict:
    host = device.get("host") if isinstance(device.get("host"), dict) else cpu_oracle.host_record()
    description = host.get("description") or cpu_oracle.host_record()["description"]
    cpu = device.get("cpu") if isinstance(device.get("cpu"), dict) else {}
    npu = device.get("npu") if isinstance(device.get("npu"), dict) else {}
    planner = device.get("planner") if isinstance(device.get("planner"), dict) else {}
    executed = _executed_names(device)
    skipped = [
        label
        for key, label in (
            ("neon_packed", "NEON packed"),
            ("gpu", "Metal"),
            ("npu", "Neural Engine"),
        )
        if not (isinstance(device.get(key), dict) and device[key].get("executed") is True)
    ]
    if cpu.get("executed") is True and cpu.get("int8_neon_median_us") is not None:
        binary_evidence = f"INT8 NEON median {cpu['int8_neon_median_us']} µs on {description}."
        binary_status = "ran"
    elif cpu.get("executed") is True:
        binary_evidence = (
            f"INT8 result matches the CPU oracle (max abs error {cpu.get('max_abs_error')}) on {description}."
        )
        binary_status = "ran"
    else:
        binary_evidence = f"INT8 lane did not execute on {description}."
        binary_status = "not_run"
    if npu.get("executed") is True:
        npu_sentence = f" Neural Engine float16 slice max abs error {npu.get('max_abs_error')}."
    else:
        npu_sentence = " Neural Engine lane did not execute."
    if executed and all(
        isinstance(device.get(key), dict) and device[key].get("matches_cpu_oracle") is True
        for key, _label in (
            ("cpu", "CPU"),
            ("packed_scalar", "packed scalar"),
            ("neon_packed", "NEON packed"),
            ("gpu", "Metal"),
            ("npu", "Core ML Neural Engine"),
        )
        if isinstance(device.get(key), dict) and device[key].get("executed") is True
    ):
        substrate = f"Executed lanes match the CPU oracle on {description}: {', '.join(executed)}."
        substrate_status = "ran"
    else:
        substrate = f"Not every executed lane matched the CPU oracle on {description}."
        substrate_status = "failed" if executed else "not_run"
    tools = device.get("tools") if isinstance(device.get("tools"), dict) else cpu_oracle.tool_versions(
        device.get("gpu", {}).get("available") if isinstance(device.get("gpu"), dict) else False
    )
    layers = [
        {"poster": "Binary base (0, 1)", "status": binary_status, "evidence": binary_evidence},
        {
            "poster": "Hybrid binary-ternary",
            "status": "ran" if cpu.get("matches_cpu_oracle") is True else binary_status,
            "evidence": (
                f"Packed and int8 results are compared with the CPU oracle on {description}."
                + npu_sentence
            ),
        },
        {"poster": "Ternary substrate (-1, 0, +1)", "status": substrate_status, "evidence": substrate},
        {
            "poster": "Tier 1 sub-symbolic I/O",
            "status": "ran" if executed else "not_run",
            "evidence": (
                f"Executed on {description}: {', '.join(executed) if executed else 'none'}. "
                f"Not executed: {', '.join(skipped)}."
            ),
        },
        {
            "poster": "Tier 2 representational compression",
            "status": "encoding_only",
            "evidence": (
                f"{facts['packed_bytes']} packed bytes versus {facts['int8_bytes']} int8 bytes "
                f"({facts['storage_ratio']:.2f} of the int8 width)."
            ),
        },
        {
            "poster": "Tier 3 sparse ternary arithmetic",
            "status": "ran" if device.get("packed_scalar", {}).get("executed") is True else "not_run",
            "evidence": (
                f"{facts['sparsity']:.3f} of the trits are zero. "
                "This is a matvec, not an associative memory."
            ),
        },
        {
            "poster": "Tier 4 executive reasoning",
            "status": "not_run",
            "evidence": "Horizon D Plane 2 is a design target. This probe does not add a reasoning system.",
        },
        {
            "poster": "Tier 5 meta-cognition",
            "status": "not_run",
            "evidence": "No meta-cognitive layer exists in the runtime. The audit here is the device oracle checks.",
        },
    ]
    return {
        "schema": "t81.poster-stack-probe.v1",
        "source": "examples/research/packed-ternary-devices/run_devices.py",
        "claim_boundary": cpu_oracle.CLAIM_BOUNDARY,
        "host": host,
        "git_sha": device.get("git_sha") or cpu_oracle.git_sha(),
        "tools": tools,
        "planner": planner,
        "encoding": facts,
        "layers": layers,
        "device": device,
    }


def main() -> int:
    device, code = run_probe()
    facts = load_encoding(io_bin())
    report = build_report(device, facts)
    failures = cpu_oracle.result_failures(device)
    if code != 0 and not failures:
        failures.append(f"run_devices.py exited {code} but recorded no oracle failure")
    report["probe_exit_code"] = code
    report["failures"] = failures
    json.dump(report, sys.stdout, indent=2)
    sys.stdout.write("\n")
    if failures:
        print("packed device stack report failed:", file=sys.stderr)
        for item in failures:
            print(f"- {item}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
