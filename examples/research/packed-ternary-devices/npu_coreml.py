#!/usr/bin/env python3
"""Build a Core ML matmul for the unpacked packed-ternary weights.

The Neural Engine has no public 2-bit trit instruction. This model is the
float16 product y = W x, where W already includes the row scale. The runner
asks Core ML for the CPU and Neural Engine and records which device the
planner selects.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

import numpy as np


def read_io(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    blob = path.read_bytes()
    rows, cols = struct.unpack_from("<II", blob)
    offset = 8
    weight = np.frombuffer(blob, dtype="<f4", count=rows * cols, offset=offset).reshape(rows, cols).copy()
    offset += 4 * rows * cols
    activations = np.frombuffer(blob, dtype="<f4", count=cols, offset=offset).copy()
    offset += 4 * cols
    expected = np.frombuffer(blob, dtype="<f4", count=rows, offset=offset).copy()
    return weight, activations, expected


# The M2 planner assigns a 4096x4096 batch-16 matmul to the Neural Engine and
# leaves 64x256 and 1024x1024 matmuls on the CPU. The real matvec occupies the
# leading slice. The rest of the matrix is zero.
NPU_DIM = 4096
NPU_BATCH = 16


def build_package(io_path: Path, package_path: Path) -> None:
    import coremltools as ct
    from coremltools.converters.mil import Builder as mb
    from coremltools.converters.mil.mil import types

    weight, _activations, _expected = read_io(io_path)
    rows, cols = weight.shape
    padded = np.zeros((NPU_DIM, NPU_DIM), dtype=np.float32)
    padded[:rows, :cols] = weight

    @mb.program(input_specs=[mb.TensorSpec(shape=(NPU_DIM, NPU_BATCH), dtype=types.fp32)])
    def matvec(x):
        baked = mb.const(val=padded, name="weight")
        return mb.matmul(x=baked, y=x, name="y")

    model = ct.convert(
        matvec,
        convert_to="mlprogram",
        compute_precision=ct.precision.FLOAT16,
        minimum_deployment_target=ct.target.macOS15,
    )
    if package_path.exists():
        import shutil

        shutil.rmtree(package_path)
    model.save(str(package_path))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: npu_coreml.py IO_BIN PACKAGE_PATH")
    build_package(Path(sys.argv[1]), Path(sys.argv[2]))
