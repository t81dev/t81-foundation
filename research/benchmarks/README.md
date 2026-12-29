# research/benchmarks

Benchmark definitions and runner wiring for performance tracking.

## Layout
- `BM_*.cpp`: benchmark suites (SIMD/base81, tensors, CanonFS, kernels)
- `BM_DPE.cpp`: DPE acceptance / topo-order / commit microbenchmarks when `T81_ENABLE_DPE=ON`
- `runner/`: benchmark runner executable entry points and microbench groups
- `results/`: stored benchmark outputs

## Build and run
```bash
cmake --build build --target benchmark_runner
./build/research/benchmarks/benchmark_runner
```

By default `benchmark_runner` applies a local smoke profile.

- `T81_BENCHMARK_PROFILE=full` enables the bounded human-usable full profile.
- `T81_BENCHMARK_PROFILE=deep` enables the exhaustive research/nightly profile.
- `T81_BENCHMARK_VERBOSE_CONSOLE=1` enables the console benchmark table.
- `T81_BENCHMARK_WRITE_REPORTS=1` writes the report artifacts.

Or via CLI wrapper:
```bash
t81 internal benchmark
```

## DPE benchmarks
When `T81_ENABLE_DPE=ON`, the benchmark runner includes the `BM_DPE_*` family.
That family now covers both:

- overhead-oriented DPE microbenchmarks
- comparative sequential-vs-pooled epoch benchmarks for `independent`,
  `chain`, and `fan-out` shapes

Focused local command:
```bash
./build/research/benchmarks/benchmark_runner \
  --benchmark_filter='^BM_DPE_' \
  --benchmark_min_time=0.001s \
  --benchmark_format=json
```

Verbose console output:
```bash
T81_BENCHMARK_VERBOSE_CONSOLE=1 \
./build/research/benchmarks/benchmark_runner \
  --benchmark_filter='^BM_DPE_' \
  --benchmark_min_time=0.001s
```

Comparative shape-focused run:
```bash
T81_BENCHMARK_VERBOSE_CONSOLE=1 \
./build/research/benchmarks/benchmark_runner \
  --benchmark_filter='^BM_DPE_(SequentialEpoch_(Independent|Chain|Fanout)|PooledEpoch_(Independent|Chain|Fanout))' \
  --benchmark_min_time=0.005s
```

## Governed workflow benchmarks
The benchmark runner also includes the `BM_Governed_*` family for operational
comparisons across governed VM and tensor-loading workflows.

Current coverage:

- `BM_GovernedVMRun_Arith_NoPolicy`
- `BM_GovernedVMRun_Arith_AllowPolicy`
- `BM_GovernedObservability_Arith_NoPolicy`
- `BM_GovernedObservability_Arith_AllowPolicy`
- `BM_GovernedRender_Arith_NoPolicy`
- `BM_GovernedRender_Arith_AllowPolicy`
- `BM_GovernedEmit_Arith_NoPolicy`
- `BM_GovernedEmit_Arith_AllowPolicy`
- `BM_GovernedCLI_VMTrace_Export`
- `BM_GovernedCLI_VMTrace_Export_Accumulator`
- `BM_GovernedCLI_VMTrace_Export_SystemIntegration`
- `BM_GovernedCLI_VMTrace_Export_WithPolicy`
- `BM_GovernedCLI_VMTrace_Export_NeuralNet`
- `BM_GovernedCLI_AxionLog_JSON`
- `BM_GovernedCLI_CodeRun_WeightsModelHash`
- `BM_GovernedCLI_CodeRun_WeightsModelHash_WithPolicy`
- `BM_GovernedCLI_CodeRun_WeightsModelHash_DenyPolicy`
- `BM_GovernedTensorLoad_LocalWeights_NoPolicy`
- `BM_GovernedTensorLoad_LocalWeights_AllowPolicy`
- `BM_GovernedTensorLoad_CanonFSHash_NoPolicy`
- `BM_GovernedTensorLoad_CanonFSHash_AllowPolicy`
- `BM_GovernedTensorLoad_HashFixture_NoPolicy`
- `BM_GovernedTensorLoad_HashFixture_AllowPolicy`

Focused local command:
```bash
./build/research/benchmarks/benchmark_runner \
  --benchmark_filter='^BM_Governed' \
  --benchmark_min_time=0.001s \
  --benchmark_format=json
```

Verbose console output:
```bash
T81_BENCHMARK_VERBOSE_CONSOLE=1 \
./build/research/benchmarks/benchmark_runner \
  --benchmark_filter='^BM_Governed' \
  --benchmark_min_time=0.001s
```

Interpretation note:

- `BM_GovernedVMRun_*` is a matched-workload policy-on vs policy-off comparison.
- `BM_GovernedTensorLoad_*_NoPolicy` vs `*_AllowPolicy` measures policy cost
  within a fixed tensor-load path.
- `BM_GovernedTensorLoad_HashFixture_*` exercises the same `TLoadHash` opcode
  against a preloaded in-memory CanonFS fixture, which helps separate
  hash-resolution path cost from persistent storage cost.
- `BM_GovernedObservability_*` materializes a stable signature over `trace` and
  `axion_log` from a completed VM run. This measures observability processing
  cost, not program execution cost.
- `BM_GovernedRender_*` formats replay-safe trace text and compact Axion audit
  JSON from a completed VM run. This is closer to CLI/operator export work than
  the signature-only lane, but still excludes file I/O.
- `BM_GovernedEmit_*` writes those rendered payloads to temp files and flushes
  them, so formatting cost and file-emission cost can be compared separately.
- `BM_GovernedCLI_*` shells out to the built `t81` binary for end-to-end export
  paths, so process startup and CLI orchestration cost are measured separately
  from the in-process emit lane.
  The `vm-trace` lane now includes both a tiny hello-world artifact and a
  looping accumulator artifact plus a larger system-integration artifact to
  avoid overfitting conclusions to one trivial trace, and a policy-file case so
  the subprocess layer includes an explicitly governed export path. It now also
  includes `neural_net.t81` as the first tensor-heavy CLI export profile. The
  family also now includes a CanonFS-backed `code run --weights-model
  sha3-256:...` lane, which measures model-hash resolution and runtime
  execution through the real CLI subprocess path rather than only the in-memory
  tensor benchmarks. That lane now also has a matched `--policy` variant, so
  the subprocess-level governance cost can be compared on the same model-backed
  workflow instead of inferred from lower-level VM-only paths, plus a matched
  deny-policy variant that measures fail-closed rejection for the same
  CanonFS-backed model workflow.
- local-weights vs CanonFS-hash remains a workflow-level path comparison and
  should not be presented as an isolated storage-layer overhead claim because
  the opcode path still differs.

## Inference comparison benchmarks

`BM_InferenceComparison.cpp` compares T81 ternary inference ops against FP32
and simulated FP16 baselines across four operation classes:

| Benchmark family                             | What it measures                             |
| -------------------------------------------- | -------------------------------------------- |
| `BM_DotProduct_{FP32,FP16Sim,T81Ternary}`    | Dot product throughput vs N                  |
| `BM_MatMul_{FP32,FP16Sim,T81Ternary}`        | N×N matrix multiply throughput vs N          |
| `BM_Attention_{FP32,T81Ternary}`             | Scaled dot-product attention vs seq length   |
| `BM_WeightLoad_{FP32,FP16Sim,TernaryPacked}` | Memory bytes per weight element              |

The ternary path uses the ops-layer reference implementation (`t81::ops::ternaccum`,
`t81::ops::twmatmul`, `t81::ops::tattn`) — weights are constrained to {-1, 0, +1}
and every multiply is replaced by a conditional ADD/SUB.  Memory efficiency:

| Format           | Bytes/weight   |
| ---------------- | -------------- |
| FP32             | 4              |
| FP16             | 2              |
| Ternary (packed) | ~0.25 (2 bits) |

Results are committed automatically by the `inference-bench` workflow to
[`research/benchmarks/results/inference_comparison.md`](results/inference_comparison.md).

Run locally:

```bash
cmake --build build --target benchmark_runner --parallel
./build/research/benchmarks/benchmark_runner \
  --benchmark_filter='^BM_(DotProduct|MatMul|Attention|WeightLoad)_' \
  --benchmark_format=json \
  --benchmark_out=inference-bench.json
```

## Reporting
- Benchmark outputs feed `docs/reference/benchmarks.md` in the current workflow.
- Keep benchmark names stable when possible to preserve historical comparability.
- Inference comparison results: [`research/benchmarks/results/inference_comparison.md`](results/inference_comparison.md)
