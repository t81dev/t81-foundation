# T81 Foundation

[English](README.md) · [简体中文](README.zh-CN.md) · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · [Русский](README.ru.md)

### Researching alternative representations, adaptive execution, and verifiable computing.

**Balanced ternary · Representation-aware AI/ML · Deterministic execution · Experimental architecture**

[Research Charter](docs/research/RESEARCH_CHARTER.md) · [Architecture Overview](docs/architecture/OVERVIEW.md) · [OS-Independent Control Plane](docs/architecture/OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md) · [5-Min Agent Sidecar Quickstart](docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md) · [Stratified AI OS Blueprint (Horizon D)](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md) · [Research Roadmap](docs/ROADMAP.md) · [AI Research Context](docs/ai-context/) · [Determinism Surface Registry](docs/governance/DETERMINISM_SURFACE_REGISTRY.md)

---

## What is T81?

**T81 Foundation is an implemented experimental computing architecture and open-source scientific research program investigating whether alternative computational representations—particularly balanced ternary (`{-1, 0, +1}`)—can provide measurable advantages over conventional binary systems.**

T81 is a **functioning research instrument**, not a paper-only concept: it defines the **Ternary Instruction Set Computer (`TISC v1.9.0`)** as its frozen instruction contract, with bounded cross-profile execution demonstrated across both a hosted virtual machine (`T81VM`) and a bare-metal freestanding microkernel environment (`Axion OS / TernaryOS` on AArch64 QEMU), paired with fail-closed policy enforcement (`Axion`), content-addressed artifact storage (`CanonFS`, `RFC-00D1` v1 JSON interchange accepted), a 15-tool native C++ MCP control plane (`t81 mcp serve`), and offline-verifiable C++23 Ed25519 receipts (`RFC-00D4`).

The project studies computation across mathematical representation, algorithms, software execution, storage, hardware architecture, and verifiable system behavior. Its lineage originates in discrete mathematics, CWEB/Hanoi, and alternative numerical systems before expanding into language, VM, instruction, policy, and research-assurance subsystems.

A secondary, explicitly experimental direction is **representation-aware adaptive execution**: selecting data representations, algorithms, and execution paths for specific workloads—especially AI/ML—while measuring the full costs of selection, conversion, computation, and accuracy. This is an architectural hypothesis, **not** an established T81 performance advantage.

Its central question is:

> Under what conditions can ternary computation outperform, simplify, or otherwise improve upon an equivalent binary approach?

The answer is not assumed. Some experiments show useful mathematical, representational, or systems-integration properties; others show that conventional binary implementations remain faster or more efficient; several fundamental questions remain blocked or unresolved.

**This is an experimental research platform, not a claim of production readiness or that a superior ternary computer has already been built.**

---

## Why Balanced Ternary?

Modern computing overwhelmingly uses binary states (`0` and `1`). Balanced ternary uses three symmetric states:

\[
T = \{-1, 0, +1\}
\]

This symmetry creates distinct properties for signed arithmetic, rounding, numerical representation, epistemic/policy logic (`-1` Deny, `0` Defer/Abstain, `+1` Allow/Commit), and grouped base-81 encoding:

| Property | Mathematical relationship |
| :--- | :--- |
| One trit | Three possible states (`-1, 0, +1`) |
| Four trits (one Base-81 digit) | \(3^4 = 81\) states |
| Six trits (one tryte) | \(3^6 = 729\) states |
| Information per trit | \(\log_2 3 \approx 1.585\) bits |

These relationships are mathematical facts. They do **not** establish that ternary processors are faster, that ternary memory is physically denser, or that ternary algorithms consume less energy. Those are engineering questions requiring matched comparisons against competent binary baselines.

---

## What We Have Learned

Research is only useful when unfavorable, negative, and blocked outcomes are published as prominently as positive ones.

| Area | Status / Outcome | Bounded Takeaway | Reference |
| :--- | :--- | :--- | :--- |
| **AVX2 Packed Ternary vs INT8** | Negative (`-1`) | Native INT8 (`17.15 GFLOP/s`) beat packed 2-bit ternary (`12.91 GFLOP/s`) by ~`32.8%`. | [Packed Ternary Report](docs/research/PACKED_TERNARY_MATVEC_PERFORMANCE_REPORT.md) |
| **Adaptive Tiering (`H04-R02`)** | Conditional (`0`) | Modeled cost advantages depend on workload, metadata, and conversion assumptions; physical speed unresolved. | [H04-R02 Results](experiments/h04_r02_adaptive_representation/RESULTS.md) |
| **Pattern Matching (`T81-AIOPT-001`)** | M1 inconclusive / M2 `EXECUTION_BLOCKED` | Passing correctness checks does not establish optimization when a workload collapses to ordinal comparison. | [T81-AIOPT-001](docs/research/aiopt/) |
| **Cross-Profile Determinism (`CPA-004`/`005`)** | Verified (bounded) | 351-byte / 17-opcode canonical program matched oracle across 3 hosted VM runs and 3 AArch64 QEMU boots. | [Determinism Registry](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) |
| **Carry Propagation (`SCG-08`)** | Option A Closed (`H02-A` Supported / `H02` Limbs Falsified) · Option B Unauthorized | `RFC-00E1` ratified; Markov carry reduction supported over $10^7$ steps while software multi-precision limb `W_ops` failed the `>2.0×` stopping rule (`12.9×–17.8×` add, `176.8×–203.7×` mul). | [`gate2_option_a/README.md`](experiments/scg08_arithmetic_work/gate2_option_a/README.md) |
| **Governed Execution (`H07`)** | Closed — Partially Supported (Regime-Bounded) | T81 won binary footprint, RSS, `p99` policy tail, and receipt integration; `Wasmtime + OPA` won AOT compute (`18.4×`) and cold-start (`3.1×`). | [H07 Comparison](docs/research/H07_WASMTIME_OPA_COMPARISON.md) |
| **Physical Ternary Silicon (`H01` / Inv 10A)** | `BLOCKED` | Software emulation on binary CPUs does not settle native ternary hardware; matched device characterization is unavailable. | [Research Charter](docs/research/RESEARCH_CHARTER.md) |

### 1. AVX2 negative result: representation density is not execution speed

Packed ternary data can reduce storage footprint, but software on binary CPUs must still unpack, decode, and execute it. In T81's historical AVX2 matrix-vector experiment:

| Implementation | Reported throughput |
| :--- | ---: |
| Native INT8 AVX2 | 17.15 GFLOP/s |
| Packed 2-bit ternary AVX2 | 12.91 GFLOP/s |

Native INT8 outperformed packed 2-bit ternary by approximately **32.8%** on that workload. This is a workload-specific empirical finding—neither a universal radix ranking nor a defect to conceal.

### 2. Adaptive representations have conditional advantages (`H04-R02`)

Investigations into adaptive representation tiering found modeled configurations where a ternary representation has lower cost than a matched binary alternative. Those advantages depend sensitively on workload assumptions, metadata overhead, conversion costs, and representation boundaries, and leave physical hardware performance unresolved.

### 3. Correctness does not establish optimization (`T81-AIOPT-001`)

Investigation `T81-AIOPT-001` evaluated representations of four-trit pattern matching. Although M1 passed exhaustive local correctness checks, the workload reduced to a simple ordinal comparison—demonstrating that passing correctness tests cannot substitute for a discriminating comparative benchmark. M2 remains `EXECUTION_BLOCKED`.

### 4. Bounded cross-profile execution (`CPA-004`/`CPA-005`)

**Classification: bounded determinism and portability, not comparative performance.** Across three hosted `T81VM` processes and three fresh bare-metal AArch64 QEMU boots (after UEFI `ExitBootServices`), a frozen 351-byte canonical program (17 TISC instructions) matched an independent mathematical oracle at all **25 observation boundaries** across all 81 registers, 1,563 logical memory words, flags, and system registers (`R75–R80`).

### 5. Active research holds (`SCG-08`, `F01`, `AXION-AI-001`)

Program **SCG-08** studies balanced-ternary carry propagation under a frozen weighted cost metric. Its Gate 1 harness is verified across 64–1024 bits against an exact arbitrary-precision oracle, while **Gate 2 empirical benchmarking remains `NO-GO`** pending explicit authorization. Active holds on `F01-HOST-BOLQ-v1` (`M1–M6 STOP`) and `AXION-AI-001` (`HD01–HD06`) remain strictly intact.

### 6. Governed execution is regime-bounded (`H07` closed)

In a reproducible Apple Silicon M2 head-to-head comparison against `Wasmtime 51.0.0` (precompiled `.cwasm`) + `OPA 1.23.0` + `OpenSSL 3.6.2` (`#906`), hypothesis **`H07`** closed as **`PARTIALLY SUPPORTED (REGIME-BOUNDED)`**:

- **Where T81 won:** Binary footprint (`5.48 MB` vs `83.36 MB`, `15.2×` smaller), daemon RSS (`3.38 MiB` vs `40.14 MiB` for OPA alone, `11.9×` lower), `p99` policy tail latency (`298 µs` vs `446 µs`, `N=1,000`), CLI-glued governed commit + Ed25519 (`2.75 ms` vs `10.64 ms`), offline receipt verification (`9.12 ms` vs `10.12 ms`), and built-in policy-pinning + Ed25519 receipt integration without external glue.
- **Where `Wasmtime + OPA` won:** Pure AOT compute (`8.52 ms` vs `157.11 ms` `.tisc` interpreter, `18.4×` faster), end-to-end cold-start (`54.23 ms` vs `168.22 ms`, `3.1×` faster), and median warm policy-only `p50` (`152.1 µs` vs `166.1 µs`).
- **Attribution:** Observed T81 advantages stem from single-binary C++23 systems integration rather than ternary arithmetic superiority.

### 7. Physical ternary computing remains open (`H01` / Investigation 10A)

Software-emulated ternary computation on binary CPUs is not equivalent to native ternary silicon. Evaluating physical devices requires matched evidence for area, energy, latency, reliability, sensing, encoding, and peripheral circuitry. Where adequate device characterization is unavailable, evaluation remains `BLOCKED`—neither claiming physical advantage nor claiming impossibility.

---

## Architecture & Subsystem Maturity

T81 organizes its implemented runtime and future Horizon D design target into four planes ([`AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md), `DEC-004`):

```text
+-------------------------------------------------------------------+
| Plane 1: Deterministic Policy & Context (Implemented)             |
|   Axion .apl (axion_root.apl) · TISC v1.9.0 · {-1, 0, +1} Lattice |
+-------------------------------------------------------------------+
                                 |
+-------------------------------------------------------------------+
| Plane 2: Stochastic / Neural Helpers (Planned — Horizon D)        |
|   Advisory Only · Zero direct write authority · < 100 MB RSS cap  |
+-------------------------------------------------------------------+
                                 |
+-------------------------------------------------------------------+
| Plane 3: Hybrid Reconciliation & Control Plane (Implemented)      |
|   15-Tool C++ MCP · DPE+MCP tx · KEV Gate · RegimeSelector R0–R4  |
+-------------------------------------------------------------------+
                                 |
+-------------------------------------------------------------------+
| Plane 0: Deterministic Foundation & Enclave Base (Implemented)    |
|   T81VM · CanonFS SHA3-512 · C++23 Ed25519 RFC-00D4 · SIMD/Metal  |
+-------------------------------------------------------------------+
```

### Core Execution Profiles

- **TISC (`v1.9.0`):** Central computational instruction contract defining opcode semantics, 64-bit state vectors, and deterministic transitions.
- **Hosted `T81VM`:** User-space deterministic interpreter, Dual-Rail `SBDR1T2D` kernels, and replay profile on Linux, macOS, and Windows.
- **Freestanding `Axion OS / TernaryOS`:** Experimental bare-metal execution profile (`t81 enclave run`, AArch64 QEMU) without host OS dependencies.
- **`CanonFS`:** Content-addressed object identity (`SHA3-512`), immutable artifact storage, `RFC-00D1` foreign-filesystem interchange, and Ed25519 `RFC-00D4` receipt bundles. Note: content identity verifies byte integrity, not external provenance truth.
- **`DAIOS` (`RFC-00D2`):** Independent, non-normative concept for deterministic AI operating systems, distinct from the implemented TISC runtime.

### Subsystem Maturity

A working implementation or draft specification does not imply equal maturity or validated advantage:

| Component | Maturity | Role & Boundaries |
| :--- | :--- | :--- |
| **TISC ISA** | Frozen | Instruction contract (`v1.9.0`, `209` opcodes, `0–173` frozen core) |
| **T81VM** | Stable | Hosted interpreter, Dual-Rail `SBDR1T2D` (`fallback_count == 0`), bounded by the [Determinism Surface Registry](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) (Trace-JIT excluded from DCP) |
| **Axion Kernel** | Stable | Fail-closed pre-side-effect policy engine (`axion_root.apl`); freestanding AArch64 enclave (`t81 enclave run`) is experimental |
| **Native C++ MCP & DPE** | Stable (bounded) | 15-tool compact JSON-RPC server (`t81 mcp serve`; draft proposal [`RFC-00D8`](docs/research/proposals/RFC-00D8-mcp-compact-envelope.md)), `DPE`+`MCP` `tx_begin`/`tx_commit`/`tx_abort` isolation, KEV/advisory fail-closed gating |
| **T81Lang** | Stable | Language frontend, standard library, and compiler targeting TISC |
| **T81 Core & Python SDK** | Stable | Canonical numeric types (`PUBLIC_API_LOCK.json` `v2.3.1`) and `ffi/python/t81/` (`t81==2.3.1` in-tree; PyPI currently serves `t81==2.3.0` until `v2.3.1` is tagged) |
| **CanonFS & Ed25519 Receipts** | Stable (bounded) | `SHA3-512` storage, [`RFC-00D1`](spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md) interchange, native C++23 Ed25519 [`RFC-00D4`](spec/rfcs/RFC-00D4-accountable-decision-bundle.md) bundles, and offline `t81 receipt export` |
| **Stratified AI OS (Horizon D)** | Planned / Design Target | Four-plane neural-symbolic target ([`AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md), `DEC-004`); Plane 2 neural OS helpers are **not implemented** |
| **DAIOS** | Concept | Forward-looking architectural concept (`RFC-00D2`) |
| **Research Experiments** | Experimental | Hypothesis testing, harnesses, and comparative benchmarks |

---

## Getting Started & Verification

### Prerequisites

- **CMake** 3.24+
- **C++23 compiler** (GCC 14+, Clang 18+, or MSVC 2022; C++20 compatibility lane supported)
- **Python** 3.10+ (governance, validation, and e2e test scripts)
- *Optional:* Ninja, QEMU AArch64 (bare-metal targets)

### 1. Build from Source & Run Core Tests

```bash
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --target t81 -j4
ctest --test-dir build --output-on-failure
```

*(On `8 GB` unified-memory hosts such as Apple Silicon M2, prefer targeted builds `cmake --build build --target <target> -j4` and filtered `ctest --test-dir build -R <regex>`.)*

### 2. 60-Second Proof (`stranger_proof`, `v2.3.1` in-tree)

Runs a self-contained **BitNet-2B streaming ingest + governed MCP session + offline Ed25519 receipt verification** proof.

> **PyPI note:** `pyproject.toml` in this tree is at `t81==2.3.1`, which includes `t81.examples.stranger_proof`. Because the `v2.3.1` release tag is not yet pushed, PyPI currently serves `t81==2.3.0` (which predates this proof). Until `v2.3.1` wheels are published, install from a local checkout:

```bash
# From a local checkout (or `pip install 't81>=2.3.1'` once v2.3.1 wheels are published)
pip install -e .
python3 -m t81.examples.stranger_proof --keep-dir ./t81_proof_out

# Re-verify the exported forensic bundle 100% offline (no server running)
python3 -m t81.examples.stranger_proof --verify-bundle ./t81_proof_out/forensic_bundle
```

See [examples/stranger-proof/README.md](examples/stranger-proof/README.md) for expected pinned `SHA3-512` and Ed25519 outputs.

### 3. End-to-End Runtime, MCP & Research Labs

```bash
# Native C++ MCP server (15 tools: Axion policy, CanonFS, DPE+MCP tx, KEV gate, Dual-Rail)
python3 examples/research/agent-receipt-sidecar/test_native_mcp.py

# Self-hosted MCP receipt dogfooding + 11-scenario compromised-agent gauntlet
bash scripts/ci/run_agent_receipt_dogfood_smoke.sh

# Full-stack CanonFS -> Axion -> TISC -> T81VM -> Dual-Rail TMatMul (bit-exact SHA3-512 receipt)
./examples/research/full-stack-t81-pipeline/run_pipeline.sh

# Heterogeneous CPU NEON <-> Apple Silicon Metal Dual-Rail decode (CPU fallback on Linux)
./examples/research/heterogeneous-dualrail/run_demo.sh --layers=8

# Ternary AI primitives, exact-rational lab, replay consensus, and deterministic risk triage
./examples/research/ternary-ai-primitives/run_primitives.sh
bash examples/research/exact-rational-lab/run_lab.sh
bash examples/research/replay-consensus/run_consensus.sh
bash examples/research/deterministic-risk-triage/run_triage_demo.sh
```

See [DUAL_RAIL_HETEROGENEOUS_TISC_NOTE.md](docs/research/DUAL_RAIL_HETEROGENEOUS_TISC_NOTE.md), [QUICKSTART.md](examples/research/agent-receipt-sidecar/QUICKSTART.md), and [THREAT_MODEL.md](examples/research/agent-receipt-sidecar/THREAT_MODEL.md) for pinned measurements, controls, and security boundaries.

### 4. Opt-In Experimental Harnesses (`SCG-08` Gate 1)

```bash
cmake -S . -B build -DT81_BUILD_EXPERIMENTS=ON -DCMAKE_BUILD_TYPE=Release
cmake --build build --target t81_exp_scg08_01_test -j4
ctest --test-dir build -R scg08 --output-on-failure
python3 scripts/ci/validate_scg08_gate1_evidence.py
```

---

## Research Methodology

Every comparative experiment in T81 must answer five questions:

1. **What is the hypothesis?** Define a falsifiable proposition.
2. **What is the baseline?** Compare against a functionally equivalent, competently optimized conventional alternative.
3. **What is measured?** Separate correctness, storage, latency, throughput, energy, and memory traffic.
4. **What are the limitations?** State assumptions, host hardware, workload scope, and unresolved dependencies.
5. **What conclusion is justified?** Distinguish supported, unsupported, inconclusive, blocked, and untested outcomes.

T81 enforces a strict evidentiary ladder—these labels are not interchangeable:

**Implemented → Tested → Measured → Comparatively established**

---

## Documentation Navigation

| Directory / File | Description |
| :--- | :--- |
| [`docs/HANDOFF.md`](docs/HANDOFF.md) | Newcomer & contributor operational handoff |
| [`docs/architecture/OVERVIEW.md`](docs/architecture/OVERVIEW.md) | Canonical architecture snapshot, layer boundaries, and four-plane alignment |
| [`docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md) | Stratified Neural-Symbolic AI OS Blueprint (*Planned / Design Target — Horizon D*, `DEC-004`) |
| [`docs/research/`](docs/research/) | Primary scientific investigations, benchmarks, and continuity records |
| [`experiments/`](experiments/) | Bounded experimental harnesses and evidence records |
| [`spec/`](spec/) | Frozen ISA specifications and accepted RFCs |
| [`docs/governance/`](docs/governance/) | Freeze boundaries, authority model, and [Determinism Surface Registry](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | Maintenance lanes and active research sequencing |
| [`docs/ai-context/START_HERE.md`](docs/ai-context/START_HERE.md) | Continuity context and live state reviews for AI collaborators |
| [`include/t81/`](include/t81/) | Frozen public C++ headers and API contracts |
| [`vm/`](vm/), [`kernel/axion/`](kernel/axion/), [`fs/`](fs/) | Core runtime implementations (`T81VM`, `Axion`, `CanonFS`) |
| [`PROJECT_STRUCTURE.md`](PROJECT_STRUCTURE.md) | Repository directory layout |
| [`SUPPORT_TAXONOMY.md`](SUPPORT_TAXONOMY.md) | Support tiers, platform boundaries, and profiles |

---

## What T81 Does Not Claim

T81 does **not** claim:

- Universal superiority of ternary computation over binary computation.
- Demonstrated superiority or commercial feasibility of native ternary silicon.
- Production readiness or a general performance advantage over optimized conventional runtimes.
- A validated adaptive AI optimizer that outperforms strong fixed-policy or algorithm-selection baselines.
- That historical PDF case-study figures constitute independently reproduced measurements.
- That ternary model weights inherently accelerate AI inference.
- That deterministic execution or policy enforcement requires a ternary virtual machine.
- That an AI-generated experiment is independently validated merely because its local tests pass.
- That merged harness code or Gate 1 qualification authorizes Phase 2 benchmarking without explicit governance approval.

---

## The Question Remains Open

Binary computing dominates modern infrastructure for compelling engineering reasons. That dominance does not eliminate the value of systematically testing where alternative representations, deterministic execution models, and future hardware substrates help—and where they do not.

**We are not building a conclusion and searching for evidence to support it. We are building the experimental foundation needed to discover the conclusion.**

---

**T81 Foundation** — Experimental Computing Architecture & Systems Research  
[License: Apache 2.0](LICENSE) · [GitHub](https://github.com/t81dev/t81-foundation)
