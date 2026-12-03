#!/usr/bin/env python3
"""Build a Core ML matmul for the unpacked packed-ternary weights.

The Neural Engine has no public 2-bit trit instruction. The execution model is
the float16 product y = W x at the 4096x4096 batch-16 shape. Smaller planner
probes are separate packages so their compute plans can be checked instead of
assumed.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

import cpu_oracle


_EXECUTION = cpu_oracle.PLANNER_EXPECTATIONS[2]
NPU_DIM = _EXECUTION["rows"]
NPU_BATCH = _EXECUTION["batch"]


def read_io(path: Path) -> tuple[object, object, object]:
    import numpy as np

    blob = path.read_bytes()
    rows, cols = struct.unpack_from("<II", blob)
    offset = 8
    weight = np.frombuffer(blob, dtype="<f4", count=rows * cols, offset=offset).reshape(rows, cols).copy()
    offset += 4 * rows * cols
    activations = np.frombuffer(blob, dtype="<f4", count=cols, offset=offset).copy()
    offset += 4 * cols
    expected = np.frombuffer(blob, dtype="<f4", count=rows, offset=offset).copy()
    return weight, activations, expected


def _save_matmul(package_path: Path, weight: object, batch: int) -> None:
    import coremltools as ct
    from coremltools.converters.mil import Builder as mb
    from coremltools.converters.mil.mil import types

    rows, cols = weight.shape

    @mb.program(input_specs=[mb.TensorSpec(shape=(cols, batch), dtype=types.fp32)])
    def matvec(x):
        baked = mb.const(val=weight, name="weight")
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
    package_path.parent.mkdir(parents=True, exist_ok=True)
    model.save(str(package_path))


def build_package(io_path: Path, package_path: Path) -> None:
    import numpy as np

    weight, _activations, _expected = read_io(io_path)
    rows, cols = weight.shape
    if rows > NPU_DIM or cols > NPU_DIM:
        raise SystemExit(f"weight {rows}x{cols} does not fit the {NPU_DIM}x{NPU_DIM} execution model")
    padded = np.zeros((NPU_DIM, NPU_DIM), dtype=np.float32)
    padded[:rows, :cols] = weight
    _save_matmul(package_path, padded, NPU_BATCH)


def build_planner_package(package_path: Path, rows: int, cols: int, batch: int) -> None:
    import numpy as np

    _save_matmul(package_path, np.zeros((rows, cols), dtype=np.float32), batch)


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "--planner":
        build_planner_package(Path(sys.argv[5]), int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
    elif len(sys.argv) == 3:
        build_package(Path(sys.argv[1]), Path(sys.argv[2]))
    else:
        raise SystemExit(
            "usage: npu_coreml.py IO_BIN PACKAGE | npu_coreml.py --planner ROWS COLS BATCH PACKAGE"
        )
