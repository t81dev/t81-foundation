#!/usr/bin/env python3
"""Map the poster stack onto this host and run only the layers that exist.

The poster draws a binary board, a hybrid encoding, a {-1, 0, +1} substrate,
then five cognitive tiers. This report runs the device probe and checks the
bottom of that drawing. Tiers 4 and 5 stay unrun: Horizon D Plane 2 is a
design target, and this probe does not add an executive or meta-cognitive system.
"""

from __future__ import annotations

import json
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
IO_BIN = ROOT / "build" / "packed_device_io.bin"
PROBE = HERE / "run_devices.py"


def read_weight(path: Path) -> tuple[int, int, list[float]]:
    blob = path.read_bytes()
    rows, cols = struct.unpack_from("<II", blob)
    count = rows * cols
    weight = list(struct.unpack_from(f"<{count}f", blob, 8))
    return rows, cols, weight


def encoding_facts(path: Path) -> dict:
    rows, cols, weight = read_weight(path)
    zeros = sum(1 for value in weight if value == 0.0)
    total = rows * cols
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


def main() -> int:
    raw = subprocess.check_output([sys.executable, str(PROBE)], text=True)
    device = json.loads(raw)
    facts = encoding_facts(IO_BIN)
    cpu = device["cpu"]
    gpu = device["gpu"]
    npu = device["npu"]
    indicators = {
        "cpu_packed_matches_onthefly": cpu.get("packed_matches_onthefly") is True,
        "gpu_matches_cpu_oracle": gpu.get("matches_cpu_onthefly") is True,
        "npu_slice_matches_cpu_oracle": npu.get("matches_cpu_oracle") is True,
    }
    layers = [
        {
            "poster": "Binary base (0, 1)",
            "status": "ran",
            "evidence": f"INT8 NEON median {cpu['int8_neon_median_us']} µs on this M2.",
        },
        {
            "poster": "Hybrid binary-ternary",
            "status": "ran",
            "evidence": (
                f"Packed 2-bit NEON matches the scalar oracle. "
                f"Neural Engine float16 slice max abs error {npu.get('max_abs_error')}."
            ),
        },
        {
            "poster": "Ternary substrate (-1, 0, +1)",
            "status": "ran",
            "evidence": "The CPU, GPU, and NPU slice all agree with the on-the-fly trit oracle.",
        },
        {
            "poster": "Tier 1 sub-symbolic I/O",
            "status": "ran",
            "evidence": "NEON, Metal, and Core ML ran. This host has no AVX or CUDA lane in the probe.",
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
            "status": "ran",
            "evidence": (
                f"{facts['sparsity']:.3f} of the trits are zero, so the packed kernel skips them. "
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
            "evidence": "No meta-cognitive layer exists in the runtime. The audit here is the three device checks.",
        },
    ]
    report = {
        "schema": "t81.poster-stack-probe.v1",
        "source": "examples/research/packed-ternary-devices/run_devices.py",
        "indicators": indicators,
        "encoding": facts,
        "layers": layers,
        "device": device,
    }
    print(json.dumps(report, indent=2))
    return 0 if all(indicators.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
