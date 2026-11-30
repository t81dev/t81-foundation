# Packed ternary device probe

Run one cache-resident `64×256` packed 2-bit matvec on the CPU and, when Metal is present, on the GPU. On Apple Silicon the NPU lane unpacks those trits and runs the same product as a Core ML float16 matmul.

```bash
python3 examples/research/packed-ternary-devices/run_devices.py
python3 examples/research/packed-ternary-devices/stack_report.py
```

`stack_report.py` reruns the probe and maps the result onto the poster layers. The binary base, the hybrid encoding, the `{-1, 0, +1}` substrate, the three device checks, and the sparse matvec run. Executive reasoning and meta-cognition do not.

The CPU lane times the existing NEON INT8 and packed 2-bit kernels in-process. The GPU lane times a Metal kernel with the same 2-bit encoding, including command-buffer commit and wait. The NPU lane unpacks those trits on the CPU and runs `y = W x` as a Core ML float16 matmul with `CPUAndNeuralEngine`. Those timings are different measurements. The frozen Xeon AVX2 result, 17.15 GFLOP/s INT8 versus 12.91 GFLOP/s packed ternary, stays the historical CPU comparison. This probe does not replace it.

The NPU model builder needs Python 3.12 and `coremltools`. On first use the runner creates `build/npu-venv` from Homebrew `python@3.12` when that interpreter exists. On this M2 planner, a 64×256 or 1024×1024 matmul stays on the CPU. A 4096×4096 batch-16 matmul is assigned to the Neural Engine, so the real matvec is placed in the leading slice of that product and the rest is zero. The NPU latency is that padded product, not the 64×256 kernel.

An agent should read three separate fields before choosing a device:

- `cpu.packed_matches_onthefly`
- `gpu.matches_cpu_onthefly` and `gpu.measurement`
- `npu.preferred_device`, `npu.executed`, and `npu.matches_cpu_oracle`

A present NPU with `executed: false` means the matvec must stay on a lane that has a kernel. This probe does not authorize SCG-08 Gate 2 or T81-AIOPT-001 M2.
