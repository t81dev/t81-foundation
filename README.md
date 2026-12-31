# T81 Foundation

[English](README.md) · [简体中文](README.zh-CN.md) · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · [Русский](README.ru.md) · [한국어](README.ko.md)

### Deterministic, three-valued (`{-1, 0, +1}`) control plane for AI agents — built on an open balanced-ternary systems research platform.

**Balanced ternary · Fail-closed `Axion` airlock · Offline Ed25519 receipts · `TISC v1.9.0` & `CanonFS`**

[5-Min Agent Sidecar Quickstart](docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md) · [OS-Independent Control Plane](docs/architecture/OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md) · [Architecture Overview](docs/architecture/OVERVIEW.md) · [Research Charter](docs/research/RESEARCH_CHARTER.md) · [Stratified AI OS Blueprint (Horizon D)](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md) · [Research Roadmap](docs/ROADMAP.md) · [AI Research Context](docs/ai-context/) · [Determinism Surface Registry](docs/governance/DETERMINISM_SURFACE_REGISTRY.md)

---

## What Is T81?

**T81 Foundation** is an experimental computing architecture and open-source systems research platform investigating alternative representations—specifically balanced ternary (`{-1, 0, +1}`)—paired with deterministic execution, content-addressed artifact storage (`CanonFS`), fail-closed pre-side-effect policy gating (`Axion`), and offline-verifiable Ed25519 receipts (`RFC-00D4`).

T81 is a **functioning research instrument**, not a paper-only concept. Today it ships two tightly linked surfaces:

1. **An OS-Independent 3-Valued AI Agent Control Plane (Ready to Try in 2 Minutes):**
   - **Three-valued gating (`+1 / 0 / -1`):** Routine actions commit atomically (`+1 Allow`), high-risk paths or commands freeze into content-addressed `CanonFS` quarantine without mutating the workspace (`0 Defer`), and forbidden actions fail closed before any side effect (`-1 Deny`).
   - **17-tool native C++ MCP server (`t81 mcp serve`) & `PreToolUse` hook bridge (`t81 hook eval`):** Zero Python runtime dependency, `~5.48 MB` binary, `~3.38 MiB` RSS, `~298 µs` `p99` policy latency (`H07`), `PathJail` confinement, isolated multi-file transactions (`t81.tx_begin`/`tx_commit`/`tx_abort`), dry-run `t81.policy_preflight`, read-set grounding (`expected_read_hashes`), structured `decision_reason` + `minimal_delta`, and read-only `t81.receipt_inspect`.
   - **5-second human review & offline verification:** `t81 receipt diff --quarantine <ref>`, `t81 receipt approve`/`reject` (with `before_sha3_512` CAS drift checks), `t81 receipt export`, and offline `t81 receipt inspect --bundle`.
   - **Pure-Python control-plane SDK (`pip install t81==4.1.0`):** `t81.McpClient`, `DEC-004` Plane 2 `t81.AdvisoryProposer` (preflight short-circuit + mandatory deterministic fallback), and Second-Frontier `t81.DifficultyRouter` / `t81.compare_providers`.

2. **A Hypothesis-Driven Scientific Research Platform (`H01`–`H08`):**
   - Frozen **Ternary Instruction Set Computer (`TISC v1.9.0`)**, hosted `T81VM` (plus Dual-Rail `(P, N)` `SBDR1T2D` kernels), experimental bare-metal freestanding `Axion OS / TernaryOS` on AArch64 QEMU (`t81 enclave run`), accepted `RFC-00D1` `CanonFS` v1 JSON interchange, and reproducible comparative benchmarks against competent binary baselines.

**This is an experimental research platform, not a claim of production readiness or universal ternary superiority.** Where binary baselines outperform ternary software implementations, those negative results are published prominently below.

---

## Try It in 2 Minutes (Agent Airlock & Offline Receipt)

### 1. Install or Build

```bash
# Python SDK (PyPI)
pip install t81==4.1.0

# Or build the native C++23 CLI (`t81`) from source (CMake 3.24+, C++23, Ninja)
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --target t81 -j4
```

*(On `8 GB` unified-memory hosts such as Apple Silicon M2, prefer targeted builds `cmake --build build --target <target> -j4` and filtered `ctest --test-dir build -R <regex>`.)*

### 2. Bootstrap an Airlock Workspace (`t81 mcp init`)

Wheels built from `main` install a `t81` command that runs the bundled native CLI, and `python -m t81` does the same. The `4.0.0` wheel on PyPI predates that command. With `4.0.0`, or with a source build, put the binary on `PATH` first:

```bash
# PyPI 4.0.0 wheel
export PATH="$(python -c 'import t81; print(t81.cli_path().parent)'):$PATH"
# Source build
export PATH="$PWD/build:$PATH"
```

```bash
# Scaffolds fail-closed axion_root.apl (path + command rules; same as agent-airlock-kit)
# and prints mcpServers JSON that points at this t81 binary
t81 mcp init --root .
```

### 3. Drive It from Python (`t81.McpClient` & `t81.AdvisoryProposer`) or a `PreToolUse` Hook

```python
from pathlib import Path
import t81

# Create the sample files this example uses. t81.tx_begin needs an existing file.
for name, body in (("src/app.py", "x = 1\n"), ("config/prod.json", '{"limit": 10}\n')):
    sample = Path(name)
    sample.parent.mkdir(parents=True, exist_ok=True)
    if not sample.exists():
        sample.write_text(body)

with t81.McpClient(".") as client:
    # Dry-run preflight with zero side effects (< 1 ms)
    pf = client.policy_preflight("axion_root.apl", ["src/app.py", "config/prod.json"])

    # Isolated transaction -> trit=0 Defer freezes candidate in CanonFS quarantine
    tx = client.tx_begin(target_path="config/prod.json", backup_dir=".bk", isolated=True)
    Path(tx["staging_path"]).write_text('{"limit": 42}\n')
    commit = client.tx_commit(
        tx_id=tx["tx_id"],
        policy_path="axion_root.apl",
        justification="Raise limit for burst traffic",
        alternatives=["Keep limit=10 and scale horizontally"],
    )
    # commit["trit"] == 0, commit["quarantine_canonfs_ref"], commit["receipt_canonfs_ref"]
```

```bash
# 5-second human review + approval + offline forensic bundle verification
t81 receipt diff    --quarantine <64-hex-qref> --root . --ledger .t81_receipt_ledger
t81 receipt approve --quarantine <64-hex-qref> --root . --ledger .t81_receipt_ledger --json
t81 receipt export  --receipt    <64-hex-rref> --out ./forensic_bundle --ledger .t81_receipt_ledger --json
t81 receipt inspect --bundle ./forensic_bundle --json

# Or wire into Claude Code / Cursor PreToolUse hooks (files + shell commands)
echo '{"tool_input":{"command":"git push origin main"}}' | \
  t81 hook eval --policy axion_root.apl --root . --json
# Exit 2 blocks both Defer and Deny. Scripts can add --trit-exit-codes to get 1 on Deny.
```

> **Security distinction:** `Axion` policy rules (`axion_root.apl`) govern **authorization** (`{-1, 0, +1}`). `RFC-00D4` Ed25519 receipts and `CanonFS` `SHA3-512` digests establish **cryptographic authenticity and tamper-evident integrity** of what was evaluated—they do not by themselves grant authorization or prove the truth of external inputs.

See [docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md](docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md), [examples/agent-airlock-ci/](examples/agent-airlock-ci/), and [examples/cost-to-outcome-frontier/](examples/cost-to-outcome-frontier/) for complete runnable scripts.

---

## Why Balanced Ternary?

Balanced ternary uses three symmetric states:

$$
T = \{-1, 0, +1\}
$$

This symmetry maps cleanly to signed arithmetic, unbiased rounding, Base-81 tryte grouping ($3^4 = 81$ states per Base-81 digit, $3^6 = 729$ states per tryte, $\log_2 3 \approx 1.585$ bits/trit), and three-valued epistemic/policy logic (`-1` Deny, `0` Defer/Quarantine/Escalate, `+1` Allow/Commit).

These are mathematical properties—not proof that ternary software is faster on binary CPUs or that physical ternary silicon is superior. Those are empirical questions tested below.

---

## What We Have Learned (Positive, Negative & Blocked Evidence)

Research is only useful when unfavorable, negative, and blocked outcomes are published as prominently as positive ones.

| Area | Status / Outcome | Bounded Takeaway | Reference |
| :--- | :--- | :--- | :--- |
| **AVX2 Packed Ternary vs INT8** | Negative (`-1`) | Native INT8 (`17.15 GFLOP/s`) beat packed 2-bit ternary (`12.91 GFLOP/s`) by ~`32.8%` due to SIMD decode overhead. | [Packed Ternary Report](docs/research/PACKED_TERNARY_MATVEC_PERFORMANCE_REPORT.md) |
| **Carry Propagation (`SCG-08`)** | Option A Closed (`H02-A` Supported / `H02` Limbs Falsified) · Option B Unauthorized | `RFC-00E1` ratified; Markov carry reduction supported over $10^7$ steps, while software multi-precision limb `W_ops` failed the `>2.0×` stopping rule (`12.9×–17.8×` add, `176.8×–203.7×` mul). | [`gate2_option_a/README.md`](research/experiments/scg08_arithmetic_work/gate2_option_a/README.md) |
| **Governed Execution (`H07`)** | Closed — Partially Supported (Regime-Bounded) | On Apple M2 vs `Wasmtime 51.0.0 + OPA 1.23.0 + OpenSSL 3.6.2`, T81 won binary footprint (`5.48 MB` vs `83.36 MB`), RSS (`3.38 MiB` vs `40.14 MiB`), `p99` policy tail (`298 µs` vs `446 µs`), and receipt integration; `Wasmtime + OPA` won AOT compute (`18.4×`) and cold-start (`3.1×`). Advantage comes from C++23 single-binary integration, not ternary math. | [H07 Comparison](docs/research/H07_WASMTIME_OPA_COMPARISON.md) |
| **Cross-Profile Determinism (`CPA-004`/`005`)** | Verified (bounded) | Frozen 351-byte / 17-opcode TISC program matched oracle at all 25 observation boundaries across 3 hosted VM runs and 3 bare-metal AArch64 QEMU boots. | [Determinism Registry](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) |
| **Adaptive Tiering (`H04-R02`)** | Conditional (`0`) | Modeled cost advantages depend sensitively on workload, metadata, and conversion assumptions; physical speed unresolved. | [H04-R02 Results](research/experiments/h04_r02_adaptive_representation/RESULTS.md) |
| **Pattern Matching (`T81-AIOPT-001`)** | M1 inconclusive / M2 retired-blocked | Passing correctness checks does not establish optimization when a workload collapses to ordinal comparison. | [T81-AIOPT-001](docs/research/aiopt/) |
| **Physical Ternary Silicon (`H01` / Inv 10A)** | `BLOCKED` | Software emulation on binary CPUs does not settle native ternary hardware; matched device characterization is unavailable. | [Research Charter](docs/research/RESEARCH_CHARTER.md) |

Active retired/parked holds (`F01-HOST-BOLQ-v1` `M1–M6 STOP`, `SCG-08` Option B unauthorized, `T81-AIOPT-001` M2, `H01`/10A `BLOCKED`, archived `AXION-AI-001` drafts) remain strictly intact.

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
| Plane 2: Stochastic / Neural Advisory (SDK Bridge; OS Planned)    |
|   Advisory Only · Zero direct write authority · Fallback required |
|   (Python AdvisoryProposer / DifficultyRouter; OS helpers = HD)   |
+-------------------------------------------------------------------+
                                 |
+-------------------------------------------------------------------+
| Plane 3: Hybrid Reconciliation & Control Plane (Implemented)      |
|   17-Tool C++ MCP · t81 hook eval · DPE+MCP tx · KEV Gate · R0–R4 |
+-------------------------------------------------------------------+
                                 |
+-------------------------------------------------------------------+
| Plane 0: Deterministic Foundation & Enclave Base (Implemented)    |
|   T81VM · CanonFS SHA3-512 · C++23 Ed25519 RFC-00D4 · SIMD/Metal  |
+-------------------------------------------------------------------+
```

| Component | Maturity | Role & Boundaries |
| :--- | :--- | :--- |
| **TISC ISA** | Frozen | Instruction contract (`v1.9.0`, `209` opcodes, `0–173` frozen core) |
| **T81VM** | Stable | Hosted interpreter, Dual-Rail `SBDR1T2D` (`fallback_count == 0`), bounded by the [Determinism Surface Registry](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) (Trace-JIT excluded from DCP) |
| **Axion Kernel** | Stable | Fail-closed pre-side-effect policy engine (`axion_root.apl`, path + command gating); freestanding AArch64 enclave (`t81 enclave run`) is experimental |
| **Native C++ MCP, Hook & DPE** | Stable (bounded) | 17-tool compact JSON-RPC server (`t81 mcp init`/`serve`), `t81 hook eval`, `DPE`+`MCP` `tx_begin`/`tx_commit`/`tx_abort` isolation (TLA+ `DpeBatchCommit`), KEV/advisory fail-closed gating |
| **CanonFS & Ed25519 Receipts** | Stable (bounded) | `SHA3-512` storage, **accepted** [`RFC-00D1`](spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md) v1 JSON interchange, native C++23 Ed25519 [`RFC-00D4`](spec/rfcs/RFC-00D4-accountable-decision-bundle.md) bundles, `t81 receipt inspect`/`diff`/`approve`/`reject`/`export` |
| **T81 Core & Python SDK** | Stable | Frozen C++ headers (`PUBLIC_API_LOCK.json` `v4.1.0`) and `sdk/python/t81/` (`t81==4.1.0`; pure-Python `McpClient`, `AdvisoryProposer`, `DifficultyRouter`, `eval_compare`) |
| **T81Lang** | Stable | Language frontend, standard library, and compiler targeting TISC |
| **Stratified AI OS (Horizon D)** | Planned / Design Target | Four-plane neural-symbolic target ([`AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md), `DEC-004`); Plane 2 neural OS subsystems are **not implemented** |
| **Draft Proposals** | Draft (Non-Blocking) | [`RFC-00D4-PQC`](docs/research/proposals/RFC-00D4-PQC-crypto-agility-addendum.md) (crypto agility targeting OpenSSL 3.5+ / `liboqs` `ML-DSA-65` for `v2.5.0`), [`RFC-00D2`](spec/rfcs/RFC-00D2-daios-target-architecture-and-sequencing.md) (DAIOS concept) |

---

## Verification & Research Labs

```bash
# Run core CTest verification
ctest --test-dir build --output-on-failure

# End-to-end 3-valued airlock + offline CI receipt bundle verification
python3 examples/agent-airlock-ci/run_agent_airlock.py

# Real 25-workflow Second-Frontier cost-to-outcome triage trace
python3 examples/cost-to-outcome-frontier/run_workflow_hygiene_triage.py

# 60-second stranger proof (BitNet-2B streaming + governed MCP + offline Ed25519 verify)
python3 -m pip install .
python3 -m t81.examples.stranger_proof --keep-dir ./t81_proof_out
python3 -m t81.examples.stranger_proof --verify-bundle ./t81_proof_out/forensic_bundle

# Native MCP suite + 11-scenario compromised-agent gauntlet
python3 examples/research/agent-receipt-sidecar/test_native_mcp.py
bash scripts/ci/run_agent_receipt_dogfood_smoke.sh
```

See [examples/stranger-proof/README.md](examples/stranger-proof/README.md), [DUAL_RAIL_HETEROGENEOUS_TISC_NOTE.md](docs/research/DUAL_RAIL_HETEROGENEOUS_TISC_NOTE.md), and [THREAT_MODEL.md](examples/research/agent-receipt-sidecar/THREAT_MODEL.md) for pinned measurements, controls, and security boundaries.

---

## Research Methodology & Evidentiary Ladder

Every comparative experiment in T81 must define a falsifiable hypothesis, a functionally equivalent optimized baseline, explicit cost/overhead accounting (selection, conversion, compute, accuracy), host/workload limitations, and an explicit conclusion classification.

T81 enforces a strict evidentiary ladder—these labels are never interchangeable:

**Implemented → Tested → Measured → Comparatively established**

### What T81 Does Not Claim

T81 does **not** claim:
- Universal superiority of ternary computation over binary computation, or that ternary weights inherently accelerate CPU inference.
- Demonstrated superiority or commercial feasibility of native ternary silicon.
- Production readiness or a general performance advantage over optimized conventional runtimes.
- That deterministic execution or policy enforcement requires a ternary virtual machine.
- That content identity or Ed25519 signatures establish the semantic truth of external inputs.
- That AI-authored summaries or self-authored passing tests constitute independent scientific validation.

---

## Documentation Navigation

| Directory / File | Description |
| :--- | :--- |
| [`docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md`](docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md) | 5-to-15 minute agent airlock, `McpClient`, and offline receipt quickstart |
| [`docs/HANDOFF.md`](docs/HANDOFF.md) | Newcomer & contributor operational handoff |
| [`docs/architecture/OVERVIEW.md`](docs/architecture/OVERVIEW.md) | Canonical architecture snapshot and layer boundaries |
| [`docs/architecture/OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md`](docs/architecture/OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md) | Control-plane substrate posture across Linux, macOS, and Windows |
| [`docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md) | Stratified Neural-Symbolic AI OS Blueprint (*Planned / Design Target — Horizon D*, `DEC-004`) |
| [`docs/research/`](docs/research/) | Primary scientific investigations, benchmarks, and continuity records |
| [`research/experiments/`](research/experiments/) | Bounded experimental harnesses and evidence records |
| [`spec/`](spec/) | Frozen ISA specifications and accepted RFCs (`RFC-00D1`, `RFC-00E1`, `RFC-0030`) |
| [`docs/governance/`](docs/governance/) | Freeze boundaries, `PUBLIC_API_LOCK.json`, and [Determinism Surface Registry](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | Maintenance lanes and active research sequencing |
| [`docs/ai-context/START_HERE.md`](docs/ai-context/START_HERE.md) | Continuity context and live state reviews for AI collaborators |
| [`PROJECT_STRUCTURE.md`](PROJECT_STRUCTURE.md) | Repository directory layout |
| [`SUPPORT_TAXONOMY.md`](SUPPORT_TAXONOMY.md) | Support tiers, platform boundaries, and profiles |

---

**T81 Foundation** — Experimental Computing Architecture & Systems Research  
[License: Apache 2.0](LICENSE) · [GitHub](https://github.com/t81dev/t81-foundation)
