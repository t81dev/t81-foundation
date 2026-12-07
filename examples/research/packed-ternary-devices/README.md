# Packed ternary device probe

This is an Apple M2 device probe for one cache-resident `64×256` packed 2-bit matvec. It is not T81-AIOPT-001 M2, which stays `EXECUTION_BLOCKED`.

The portable CPU oracle always runs. It is a float64 matvec of the logical trits. CPU int8, the packed scalar, and any NEON, Metal, or Neural Engine result that actually ran are compared with that oracle. A lane matches when its max abs error is `<= 2e-2`. The process exits nonzero on a mismatch, or when a lane is marked executed without that comparison. Metal, NEON, and Core ML are skipped on hosts that do not have them. A skip is not recorded as a run.

```bash
python3 examples/research/packed-ternary-devices/run_devices.py
python3 examples/research/packed-ternary-devices/stack_report.py
```

`stack_report.py` reruns the probe and maps the result onto the poster layers. Executive reasoning and meta-cognition do not run. The host line is taken from the machine (`Darwin`/`Linux`, architecture, and the Darwin chip name when `sysctl` or `system_profiler` provides one). The JSON also records the git SHA, the Python version, the `coremltools` version when that package imports, and whether Metal was available.

On Apple Silicon the NPU lane unpacks the trits and runs `y = W x` as a Core ML float16 matmul with `CPUAndNeuralEngine`. The CPU lane times the existing NEON INT8 and packed 2-bit kernels in-process when that binary runs. The GPU lane times a Metal kernel with the same 2-bit encoding, including command-buffer commit and wait. Those timings are different measurements. The frozen Xeon AVX2 result, 17.15 GFLOP/s INT8 versus 12.91 GFLOP/s packed ternary, stays the historical CPU comparison. This probe does not replace it and does not authorize SCG-08 Gate 2.

The NPU model builder needs Python 3.12 and `coremltools`. On first use the runner creates `build/npu-venv` from Homebrew `python@3.12` when that interpreter exists. Set `T81_NPU_PYTHON` to skip that search. The report checks three planner expectations instead of assuming them: `64×256` batch-1 on the CPU, `1024×1024` batch-1 on the CPU, and `4096×4096` batch-16 on the Neural Engine. The executed model is the last of those, with the real matvec in the leading slice and the rest zero. If Core ML is not queried, the report states the expectations and says they were not assumed.

Read these fields before treating a lane as a measurement:

- `cpu.matches_cpu_oracle` and `cpu.max_abs_error`
- `packed_scalar.matches_cpu_oracle` and `neon_packed.matches_cpu_oracle`
- `gpu.executed`, `gpu.matches_cpu_oracle`, and `gpu.max_abs_error`
- `npu.preferred_device`, `npu.executed`, `npu.matches_cpu_oracle`, and `npu.max_abs_error`
- `planner.statement`, `planner.checked`, and `planner.matches`
- `host`, `git_sha`, and `tools`

A present Neural Engine with `executed: false` means the matvec must stay on a lane that has a kernel. The receipt template is [`docs/records/status-history/PACKED_TERNARY_APPLE_M2_DEVICE_PROBE_RECEIPT_TEMPLATE.md`](../../../archive/records/status-history/PACKED_TERNARY_APPLE_M2_DEVICE_PROBE_RECEIPT_TEMPLATE.md). Fill it from `stack_report.py` after the M2 run. Do not invent the timings.

Linux CI runs the oracle and report tests, and skips the Apple backends:

```bash
python3 tests/python/test_packed_ternary_device_probe.py -v
```
