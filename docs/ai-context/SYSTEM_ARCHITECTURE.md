# T81 Research Continuity — SYSTEM_ARCHITECTURE

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 Research Continuity — SYSTEM_ARCHITECTURE](#t81-research-continuity-—-system_architecture)
  - [1. Subsystem Architecture Map](#1-subsystem-architecture-map)
  - [2. Core Subsystems and Responsibilities](#2-core-subsystems-and-responsibilities)
    - [2.1 TISC Instruction Set Architecture (Computational Contract)](#21-tisc-instruction-set-architecture-computational-contract)
    - [2.2 T81VM Virtual Machine Core (Hosted Execution Profile)](#22-t81vm-virtual-machine-core-hosted-execution-profile)
    - [2.3 Axion OS / TernaryOS HAL (Freestanding Execution Profile)](#23-axion-os--ternaryos-hal-freestanding-execution-profile)
    - [2.4 Axion Policy Governance Engine](#24-axion-policy-governance-engine)
    - [2.5 CanonFS Content-Addressed Identity File System](#25-canonfs-content-addressed-identity-file-system)
    - [2.6 T81Lang Tooling & Compiler](#26-t81lang-tooling-&-compiler)
    - [2.7 Deterministic Soft-Float Subsystem (RFC-0030)](#27-deterministic-soft-float-subsystem-rfc-0030)
    - [2.8 AI Model Intake & Tensor Bridge](#28-ai-model-intake-&-tensor-bridge)
  - [3. DAIOS Target Architecture & Layering (RFC-00D2)](#3-daios-target-architecture-&-layering-rfc-00d2)
  - [4. Implementation Maturity Matrix](#4-implementation-maturity-matrix)
  - [5. Architectural Limitations & Integration Gaps](#5-architectural-limitations-&-integration-gaps)
  - [2026-10-31 architecture boundary note](#2026-10-31-architecture-boundary-note)
  - [2026-11-05 execution-profile boundary and pending ISA contract](#2026-11-05-execution-profile-boundary-and-pending-isa-contract)
  - [2026-11-30 Runtime, Control-Plane & Self-Hosting Topology Update](#2026-11-30-runtime-control-plane-&-self-hosting-topology-update)
  - [2026-12-08 Post-`v3.0.0` Control-Plane & `v3.1.0` Wave Update](#2026-12-08-post-`v300`-control-plane-&-`v310`-wave-update)
  - [2026-12-11 Substrate / Ecosystem Boundary (`v4.0.0` on `main`)](#2026-12-11-substrate--ecosystem-boundary-`v400`-on-`main`)
  - [2026-12-29 architecture refresh on PR `#993`](#2026-12-29-architecture-refresh-on-pr-`#993`)
  - [2026-12-30 post-`#997` & `fix/eval-correctness` sync](#2026-12-30-post-`#997`-&-`fixeval-correctness`-sync)

<!-- T81-TOC:END -->


**Document ID:** `docs/ai-context/SYSTEM_ARCHITECTURE.md`
**Version:** 1.2.3 · **Last Reviewed:** 2026-12-30
**Source Snapshot:** `origin/main` at `56ec261d6` (PR `#997`; tag `v4.0.0` remains `d9d27885`; unmerged branch `fix/eval-correctness` at `bdd7b4541`). Canonical layer snapshot: [`docs/architecture/OVERVIEW.md`](../architecture/OVERVIEW.md). Substrate/ecosystem split: [`docs/architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md`](../architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md). Control-plane substrate: [`docs/architecture/OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md`](../architecture/OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md).
**Status:** Non-normative architecture index; not a complete integration trace or production conformance certificate

---

## 1. Subsystem Architecture Map

T81 has documented policy, runtime, model-intake, and artifact surfaces with different maturity levels. The diagram is a **conceptual map**, not one verified end-to-end call path or a universal claim of bit-exact cross-platform behavior.

```mermaid
graph TD
    UserCLI[T81 CLI / Tooling] --> T81Lang[T81Lang Compiler / AST / IR]
    UserCLI --> AIBridge[AI Model Intake Bridge GGUF/Safetensors]

    T81Lang --> TISCContract[TISC Instruction Set Architecture Contract]
    AIBridge --> ModelTensors[Model Weights & Tensors]

    subgraph "Execution Profile 1: Hosted T81VM (DCP Boundary)"
        TISCContract --> T81VM[T81VM Interpreter / State Core]
        ModelTensors --> T81VM
        T81VM <--> AxionEngine[Axion Policy Kernel eval_axion_call]
        T81VM <--> SoftFloat[Deterministic Soft-Float CORDIC RFC-0030]
        T81VM <--> CanonFS[CanonFS Content-Addressed VFS RFC-00D1]
        T81VM -. Hosted Execution .-> BinaryHost[Host OS: Linux / macOS / Windows / WASM]
    end

    subgraph "Execution Profile 2: Freestanding Axion OS / TernaryOS"
        TISCContract --> FreestandingHAL[cpa004_evaluator / Axion HAL]
        FreestandingHAL --> BareMetal[Bare-Metal AArch64 / QEMU Virt Post-ExitBootServices]
    end

    CanonFS --> Evidence[RFC-00D4 Ed25519 receipts and offline t81 receipt verify-packet]
    Evidence --> SecondFrontier[Python SDK t81==4.0.0 and 17-tool MCP, RFC-00D8 accepted]

    subgraph "Independent Research Direction: DAIOS Target Layers (RFC-00D2)"
        L1[1. Deterministic Execution Substrate - REAL]
        L2[2. Policy & Admission Layer - REAL]
        L3[3. Immutable Artifact & Provenance Layer - REAL]
        L4[4. AI Object Layer - REAL / BOUNDED]
        L5[5. AI Runtime Layer - PARTIAL]
        L6[6. System / Bare-Metal Layer - PROPOSED / INDEPENDENT]
    end
```

---

## 2. Core Subsystems and Responsibilities

Source paths in §2–§5 were remapped to the current repository layout on 2026-12-29. Maturity labels are unchanged.

### 2.1 TISC Instruction Set Architecture (Computational Contract)
- **Path:** `include/t81/isa/opcodes.hpp`, `runtime/isa/`, `spec/tisc-spec.md`
- **Role:** The core computational instruction contract defining state transitions on a 64-bit virtual register machine (`STATE = (R, PC, SP, FLAGS, MEM, META)`). It defines opcode semantics across arithmetic, logic, control flow, memory operations, and system interactions.
- **Maturity:** **FROZEN CONTRACT & ACTIVE DUAL-PROFILE TARGET**.
- **Execution Profiles:**
  1. **Hosted Profile (T81VM):** C++ runtime implementing full VM interpretation, JIT exploration, FFI, dynamic Axion policy checks, and CanonFS virtual storage on conventional operating systems.
  2. **Freestanding Profile (Axion OS / HAL):** Freestanding C++ evaluator (`ternaryos/hal/cpa004_evaluator.{hpp,cpp}` on the experimental CPA integration branch; absent from `main`) operating directly on bare-metal AArch64 post-`ExitBootServices`, with zero host OS dependencies, static machine allocation (14,816 bytes machine storage, 128-byte stack frames), and streaming JSON serialization.

### 2.2 T81VM Virtual Machine Core (Hosted Execution Profile)
- **Path:** `runtime/vm/vm.cpp`, `include/t81/vm/vm.hpp`
- **Role:** Deterministic Core Profile (DCP) execution engine on hosted platforms. Decodes TISC bytecode, manages VM memory frames, and enforces pre-dispatch policy checks (`eval_axion_call`).
- **Maturity:** **BETA RUNTIME**. Specific deterministic call paths have reported tests; parity across all programs, features and platforms is not established by this index.

### 2.3 Axion OS / TernaryOS HAL (Freestanding Execution Profile)
- **Path:** `research/ternaryos/hal/` (the `cpa004_evaluator.cpp` evaluator is on the experimental CPA integration branch)
- **Role:** Freestanding TISC execution evaluator embedded into bare-metal UEFI/QEMU boot flows. Evaluates admitted instruction subsets without host C runtime, memory allocators, STL, or dynamic operating system services.
- **Maturity:** **VERIFIED BOUNDED FREESTANDING RUNTIME** (CPA-004/CPA-005: 25 matching state boundaries across hosted and guest runs).

### 2.4 Axion Policy Governance Engine
- **Path:** `runtime/kernel/axion/`, `include/t81/axion/`
- **Role:** Pre-side-effect access control kernel. Evaluates authorization rules prior to state mutations, filesystem I/O, or external FFI dispatches.
- **Maturity:** **ALPHA GOVERNANCE**. Fails closed; logs explicit rejection reasons in `vm->state().axion_log` on denial.

### 2.5 CanonFS Content-Addressed Identity File System
- **Path:** `runtime/fs/`, `include/t81/canonfs/`
- **Role:** Content-addressed VFS implementing cryptographic hash verification (CanonHash-81), portable storage mapping (`storage_key_v1` and `snapshot_storage_key_v1` using `h1-<64_hex_digits>` paths), and foreign file system interchange ([RFC-00D1](../../spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md)).
- **Maturity:** **BETA IDENTITY FS**. Provides immutable artifact storage, provenance manifests, and export/import contracts (`t81.canonfs-import.v1`, `t81.canonfs-export.v1`).

### 2.6 T81Lang Tooling & Compiler
- **Path:** `runtime/lang/`, `include/t81/lang/`
- **Role:** High-level source lexer, parser, AST builder, IR generator, and TISC bytecode compiler.
- **Maturity:** **BETA LANGUAGE**. Supports structured control flow, domain assertions, and TISC compilation.

### 2.7 Deterministic Soft-Float Subsystem (RFC-0030)
- **Path:** `runtime/isa/math/`, `runtime/vm/determinism/`
- **Role:** Software implementation of transcendental math functions (sin, cos, exp, log, CORDIC) to eliminate platform-dependent `libm` floating-point rounding discrepancies.
- **Maturity:** **FUNCTIONAL / DCP**. Essential for bit-exact cross-platform neural network trace replay.

### 2.8 AI Model Intake & Tensor Bridge
- **Path:** `cli/model/`, `cli/cli/ai/`
- **Role:** Metadata bridge for inspecting GGUF and Safetensors model headers, inventorying weight tensors, and packing 2-bit tryte weights (`.t81w`).
- **Maturity:** **METADATA BRIDGE**. Inspects tensor geometry and converts weights; CPU execution uses SWAR emulation.

---

## 3. DAIOS Target Architecture & Layering (RFC-00D2)

Draft/informational [RFC-00D2](../../spec/rfcs/RFC-00D2-daios-target-architecture-and-sequencing.md) **proposes** a six-layer target architecture. It guides planning (*design ahead, implement behind proof*) and does not accept new runtime APIs or certify each layer as integrated.

| Layer ID | Layer Name | Material Implementation Reality | Current Build-Against Scope |
| :--- | :--- | :--- | :--- |
| **Layer 1** | **Deterministic Substrate** | **REAL** | T81VM, DCP determinism, soft-float math (RFC-0030), cross-platform CTest suites. |
| **Layer 2** | **Policy & Admission** | **REAL** | Axion pre-side-effect evaluation, fail-closed policy checks, audit logging. |
| **Layer 3** | **Immutable Artifacts** | **REAL** | CanonFS content-addressed storage, provenance manifests (RFC-00D1). |
| **Layer 4** | **AI Object Layer** | **REAL / BOUNDED** | Bounded family (`assess-fixed`, `route-fixed`, `classify-fixed`). |
| **Layer 5** | **AI Runtime Layer** | **PARTIAL** | Model intake bridge, Safetensors header parsing, deterministic trace cache. |
| **Layer 6** | **System / Bare-Metal** | **DEFERRED** | Bare-metal kernel / TernaryOS deferred until Layers 1–4 are fully stabilized. |

---

## 4. Implementation Maturity Matrix

| Component / Subsystem | Source Path | Target RFC / Spec | Test Verification Target | Maturity Level |
| :--- | :--- | :--- | :--- | :--- |
| **TISC ISA Core** | `runtime/isa/` | `spec/tisc-spec.md` | `tisc_opcode_matrix_test`, `tisc_opcode_family_semantics_test` | **Frozen (v1.9.0)** |
| **T81VM DCP Engine** | `runtime/vm/` | `spec/t81vm-spec.md` | `tests/cpp/vm_determinism_property_test.cpp` | **Beta Runtime** |
| **Axion Policy Engine** | `runtime/kernel/axion/` | `spec/axion-kernel.md` | `axion_policy_conformance_matrix_test` | **Alpha Governance** |
| **CanonFS Interchange** | `runtime/fs/` | `spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md` | `canonfs_interchange_test` | **Beta Identity FS** |
| **Soft-Float CORDIC** | `runtime/isa/math/` | `spec/rfcs/RFC-0030-deterministic-math-subsystem.md` | `test_t81float_soft_math` | **Functional / DCP** |
| **Accountable Evidence** | `examples/governance/`, `cli/cli/core/cmd_receipt*.cpp`, `runtime/src/crypto/` | [RFC-00D4 Accepted](../../spec/rfcs/RFC-00D4-accountable-decision-bundle.md) | Offline receipt inspect/diff/approve/reject/export/verify-* plus precursor tests | **Accepted custody surface; precursor report is historical** |
| **Ternary Hardware RTL** | `rtl/core/` | `t81-hardware` repo | Verilog / SystemVerilog simulation | **Experimental / RTL** |
| **2-Bit MatVec SIMD** | `research/experiments/packed_ternary_matvec/` | `docs/research/PACKED_TERNARY_MATVEC_PERFORMANCE_REPORT.md` | `t81_packed_ternary_matvec` | **Experimental / Frozen** |

---

## 5. Architectural Limitations & Integration Gaps

1. **Software CPU Emulation Tax:** Binary vector ALUs (AVX2/NEON) incur heavy bit-shuffle overhead when unpacking 2-bit tryte fields during MatVec execution, limiting performance to $75.3\%$ of INT8 AVX2.
2. **Durable Witness Isolation:** As demonstrated in `research/experiments/durable_witness/`, an isolated SQLite WAL witness store remains vulnerable to snapshot rollback unless paired with external monotonic sequence counters or append-only HMAC receipt ledgers.
3. **Interchange Scope Boundaries:** RFC-00D1 v1 JSON interchange is **Accepted** (2026-12-06). Archive/bundle export, symlink interchange, and live-sync remain explicitly out-of-scope for v1 (not “draft v1”).
4. **Hardware Substrate Disconnect:** RTL in `rtl/core/t81_top.sv` uses 2-bit binary representations per trit; no physical 3-state semiconductor characterization data exists in the repository.
5. **Preserved Normative TISC Discrepancies (Unresolved):**
   - **Memory Operands:** `runtime/vm/vm.cpp` and `spec/tisc/opcode-semantics.md` use direct immediate addresses for Load and Store, whereas `spec/tisc-spec.md` specifies register-indirect addressing (`R[RS]`).
   - **Branch Operands:** `runtime/vm/vm.cpp` and `spec/tisc/opcode-semantics.md` evaluate immediate branch targets and test register $R[B]$ for JZ/JNZ, whereas `spec/tisc-spec.md` specifies register-indirect targets and FLAGS-based zero testing.
   - **TXor Operation:** Runtime evaluates balanced wrapped difference `((lhs - rhs + 1) % 3) - 1`, while historical prose labels TXor as "XOR / Sum".
   - **Opcode Inventories:** Discrepancy between 174 capability-frozen opcodes, 209 registry entries, and 244 named C++ header opcodes (with undefined opcodes 221–223 and 247–255).

---

## 2026-10-31 architecture boundary note

The reported ADM-2 M1 local branch is not an admitted production layer or a verified end-to-end integration. Do not infer expanded DAIOS layer maturity, Axion authority, or DCP coverage from selected macOS ARM64 CTests or successful translation-unit compilation. Architecture changes require inspected diffs, accepted contracts, and scoped validation.

---

## 2026-11-05 execution-profile boundary and pending ISA contract

**Cross-profile experimental boundary:** CPA-004/005 demonstrated the canonical 351-byte program across hosted T81VM and freestanding Axion/TernaryOS after `ExitBootServices`. CPA-006 expanded the *same implemented semantic profile* to 19 frozen cases, including successful Halt, runtime trap, admission rejection and step-budget exhaustion, with 57 hosted and 57 QEMU executions. The freestanding evaluator and CPA-006 artifacts are on the experimental integration branch, **not on current main**. See [PR #710](https://github.com/t81dev/t81-foundation/pull/710), merged into `experiment/cpa005-integration-base`; [PR #709](https://github.com/t81dev/t81-foundation/pull/709) remains an open draft. Do not infer that main contains the evaluator.

**ISA-001 source-level divergence:** Main normative `spec/tisc-spec.md` describes `Load: R[A] = MEM[R[B]]` and `Store: MEM[R[A]] = R[B]`, whereas hosted VM uses direct A/B logical addresses. Main specification calls for register-derived branch targets and FLAGS-tested conditional predicates, whereas hosted VM uses immediate target A and register-tested JZ/JNZ (JN/JP use flags). Scalar TXor implementation is `wrap3(lhs - rhs)` for trit-clamped operands; documentary 'XOR / Sum' wording is ambiguous. Core capability freeze covers bytes 0–173, while header and registry contain conflicting extension assignments. Optional LLVM/MLIR branch lowering also diverges from hosted VM operand conventions; **do not extend CPA conformance claims to these backends**.

**Proposed, not approved:** One forward versioned authoritative TISC transition contract plus explicit historical CPA-profile interpretation. No implicit reinterpretation of raw 13-byte binaries. The new contract must define operands, tags, flags, PC progression, trap/side-effect ordering, opcode profile admission and artifact-to-profile binding before implementation. Preserve CPA evaluators and evidence byte-for-byte. Architecture layers and DAIOS maturity labels above remain unchanged by this assessment.

---

## 2026-11-30 Runtime, Control-Plane & Self-Hosting Topology Update

**Status:** Non-normative subsystem topology refresh covering merged `origin/main` (`356a3678c`) and `cursor/self-hosting-ternary-ai` (`4aa043730` + working tree at verification time; merged via `#925` as `fc1c8800b`). Preserves frozen `TISC v1.9.0`, `PUBLIC_API_LOCK.json` `v2.3.1` (`git diff include/` empty), `DEC-004` (`Plane 2` Horizon D neural OS helpers remain *Planned / Design Target*), and all older dated snapshots above.

- **Current Source Layout (Post-Monolith-Split Reconciliation):** Historical `src/vm/`, `src/axion/`, and `src/core/fs/` paths in §2–§4 above correspond to current modular locations: `vm/` (`vm.cpp`, `vm_support.cpp`, `tensor_helpers.cpp`, `internal/*.inc`, `jit/jit_compiler.cpp`), `kernel/axion/`, `fs/`, `lang/`, `src/crypto/ed25519_bundle.cpp`, `src/provider/`, and `cli/cli/core/` (`main.cpp`, `driver.cpp`, `cmd_*.cpp`, `mcp_server.cpp`).
- **Native C++ MCP Control Plane (`cli/cli/core/mcp_server.cpp`):** 17-tool compact JSON-RPC server (`t81 mcp init`/`serve`, `t81.receipt_inspect`, `t81.policy_preflight`, `decision_reason`/`minimal_delta`, `expected_read_hashes`, `agent_advisory`; compact framing described by draft proposal [`RFC-00D8`](../research/proposals/RFC-00D8-mcp-compact-envelope.md), with no accepted `spec/rfcs` record for `00D8`) plus `t81 hook eval` PreToolUse bridge enforces `--root` path confinement, `DPE`+`MCP` `tx_begin`/`tx_commit`/`tx_abort` isolation (TLA+ `DpeBatchCommit`), immutable `axion_root.apl`, KEV/advisory fail-closed gating, and offline `t81 receipt inspect`/`diff`/`approve`/`reject`/`export` Ed25519 bundles (`src/crypto/ed25519_bundle.cpp`).
- **Four-Plane Stratified Alignment (`AI_OS_STRATIFIED_BLUEPRINT.md`, `DEC-004`):** `Axion`/`TISC` form Plane 1, the 17-tool MCP + `t81 hook eval` + `DPE` + `RegimeSelector` (`R0`–`R4`) reconciliation surface forms Plane 3, and `CanonFS` + `RFC-00D4`/`00D6` Ed25519 receipts + `t81 enclave run` form Plane 0. Python `t81.AdvisoryProposer` provides a Plane 2 advisory-only SDK bridge with mandatory deterministic fallback; Horizon D Plane 2 neural OS helpers remain strictly *Planned / Design Target* (`< 100 MB` RSS cap).
- **Branch Additions (`cursor/self-hosting-ternary-ai`, Sprints 1–3; merged via `#925`):**
  - **VM & Tier6 Transformer Paths:** `vm/vm.cpp`, `vm/vm_support.cpp`, `vm/tensor_helpers.cpp`, and `vm/internal/vm_ai_opcodes.inc` enable `Tier5 -> Tier6` (`72,171` shape ceiling) and non-canonical host-float transformer fast paths while preserving `canonical_fixed_authoritative()` as the DCP scalar reference path; `vm/jit/jit_compiler.cpp` adds `Int` register-tag deopt guards on comparison opcodes (JIT remains `Experimental` / non-DCP).
  - **CLI & Policy Pinning:** `cli/cli/core/cmd_vm_tisc_ir.cpp` adds `t81 vm run --canonfs-root --verify-determinism --json` (`t81.vm-run.v1`); `cli/cli/core/driver.cpp` conditionally attaches CanonFS only when `T81_CANONFS_ROOT` is set or the program contains CanonFS/weights/Axion opcodes; `cli/cli/core/mcp_server.cpp` enforces `require-prog-sha3-512:` pinning and `sbdr_path` `SBDR1T2D` (`K* = 0`) mounting in `t81.tx_commit` plus `.tisc` `Program` archive verification/execution in `t81.verify_subgraph`/`t81.run_subgraph`.
  - **Python Self-Hosting Loop Tooling:** `sdk/python/t81/__init__.py` (`_HAS_NATIVE_EXT` + `<repo>/build/t81` CLI fallback), `sdk/python/t81/tisc_codegen.py` (`TiscGraphCompiler` verify-and-repair loop), `tools/pack_ternary_model.py`, `tools/auto_quantize_gate.py`, and `examples/self-hosting-loop/bootstrap_loop.py` orchestrate a bounded synthetic self-hosting compiler loop gated fail-closed before commit.

---

## 2026-12-08 Post-`v3.0.0` Control-Plane & `v3.1.0` Wave Update

**Status:** Non-normative topology refresh against `v3.0.0` (`db5683ca` / `b74d33f9`) and the verified local `v3.1.0` working tree. Preserves frozen `TISC v1.9.0`, `PUBLIC_API_LOCK.json` `3.0.0` (`git diff include/` empty), and all retired/parked research holds.

- **MCP Control Plane Modularization & Accepted `RFC-00D8`:** `cli/cli/core/mcp_server.cpp` extracted its JSON parser/escaping, `PathJail`/atomic I/O, Axion policy/glob evaluation, and TISC static subgraph verification into `cli/cli/core/mcp_internal/{mcp_json,mcp_io_jail,mcp_policy_eval,mcp_tisc_subgraph}.{hpp,cpp}` with direct unit coverage in `tests/cpp/mcp_jsonrpc_fuzz_smoke_test.cpp`. [`spec/rfcs/RFC-00D8-mcp-compact-envelope.md`](../../spec/rfcs/RFC-00D8-mcp-compact-envelope.md) is now **Accepted** (`17/17` tools verified in `test_native_mcp.py`, `check_agent_synthesis_gate.py` PASSED).
- **`RFC-00D9` Receipt-Backed Capability Elevation:** Formal TLA+ safety specification [`spec/formal/TernaryOSCapabilityElevation.tla`](../../spec/formal/TernaryOSCapabilityElevation.tla) (`NoSelfMintedElevation`, `RevocationMonotonicity`, `ImmutablePolicyRootScope`, `PolicyBindingAndBudget`) is wired into `.github/workflows/tla-verify.yml`. Offline Ed25519 grant/revocation/verification CLI (`cli/cli/core/cmd_receipt_elevation.{hpp,cpp}`: `t81 receipt grant-elevation`/`revoke-elevation`/`verify-elevation`) and optional `elevation_grant_ref` enforcement in `t81.policy_preflight` and `t81.tx_commit` are verified end-to-end (`t81_rfc00d9_capability_elevation_test`).
- **Bounded `DEC-004` D1 Prototype & Narrow `RFC-00D0` Resolver Seed:** `examples/research/dec004-d1-advisory-prototype/d1_regime_advisor.py` (`t81_dec004_d1_advisory_test`) demonstrates a `< 1 KB` Plane 2 advisory scorer strictly behind `t81.AdvisoryProposer` with mandatory deterministic fallback and `t81.eval_compare` evaluation. `sdk/python/t81/base81_resolver.py` (`t81_base81_resolver_test`, re-exported from `t81`) provides a zero-network deterministic `RFC-00D0` Base-81 service descriptor and resolution-trace seed.

---

## 2026-12-11 Substrate / Ecosystem Boundary (`v4.0.0` on `main`)

**Status:** Non-normative topology refresh against `origin/main` `d9d27885`, which is tag `v4.0.0`. `PUBLIC_API_LOCK.json`, `pyproject.toml`, and `SUBSTRATE_CONTRACTS.json` are `4.0.0`. PyPI serves `t81==4.0.0`. Frozen `TISC v1.9.0` and the active holds are unchanged. Older sections above stay as dated snapshots.

- **Bedrock inside this repository:** TISC, T81VM, Axion, CanonFS, Ed25519/PQC receipt custody, the 17-tool MCP core, `include/t81/`, `sdk/python/t81/`, and `docs/governance/SUBSTRATE_CONTRACTS.json`. The written boundary is [`SUBSTRATE_ECOSYSTEM_BOUNDARY.md`](../architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md). The layer snapshot is [`OVERVIEW.md`](../architecture/OVERVIEW.md).
- **Outside this repository:** IDE and editor integrations, reusable CI actions, multi-agent orchestrators and dashboards, external model-evaluation campaigns, and experimental hardware or OS targets. They depend on `t81>=4.0.0,<5.0.0`. The in-repo starter is `examples/external-consumer-template/`.
- **Offline packet verification:** `t81 receipt verify-packet --packet <dir> [--json]` (`cli/cli/core/cmd_receipt_elevation.cpp`, contract id `t81.eval-packet-verify.v1`) is locked in `SUBSTRATE_CONTRACTS.json` and checked by `tests/python/test_substrate_contracts.py` against `examples/research/dec004-second-frontier-eval/sample_packet`.
- **Release:** tag `v4.0.0` is `d9d27885`. [Release run 48816009214](https://github.com/t81dev/t81-foundation/actions/runs/48816009214) published the GitHub release. [Python Wheels run 48816009302](https://github.com/t81dev/t81-foundation/actions/runs/48816009302) published `t81==4.0.0` to PyPI. [Docker run 48816009754](https://github.com/t81dev/t81-foundation/actions/runs/48816009754) failed because `Dockerfile` copied `tools/docker`; those scripts now live in `cli/docker/`.

---

## 2026-12-29 architecture refresh on PR `#993`

**Status:** Non-normative refresh merged to `main` as `24742f65f` through PR `#993`. Frozen `TISC v1.9.0` and `include/t81/**` are unchanged.

- **New layer docs:** [`mcp-control-plane.md`](../architecture/layers/mcp-control-plane.md), [`t81lang.md`](../architecture/layers/t81lang.md), and [`python-sdk.md`](../architecture/layers/python-sdk.md), with matching diagrams under [`docs/architecture/diagrams/`](../architecture/diagrams/README.md).
- **Dependency firewall:** The orphaned CSI files moved to `archive/legacy/legacy_orphans/vm/`. The CLI reads Dual-Rail telemetry through `runtime/src/vm/dualrail_telemetry.hpp`. See [`DEPENDENCY_FIREWALL.md`](../architecture/DEPENDENCY_FIREWALL.md).
- **Governance classes:** MCP, Ed25519 receipts, provider governance, the Python SDK, and the CLI are Governed non-DCP.
- **BigInt rendering:** `runtime/src/core/canonical_bigint_str.hpp` renders canonical balanced ternary outside the frozen API.
- **AI Experiments CI:** The workflow now covers the AI sandbox boundary, AI CLI smoke, TLOADHASH, VM trace evidence, and phase-1 opcode conformance.
- **SDK reference:** `sdk/python/t81/discrete_process.py` is a pure-Python Dual-Rail integer accumulation reference for small fixtures.

---

## 2026-12-30 post-`#997` & `fix/eval-correctness` sync

**Status:** Non-normative topology sync covering `origin/main` at `56ec261d6` (`#995`, `#996`, `#997`) and unmerged branch `fix/eval-correctness` at `bdd7b4541` (`17080c2cd`, `#999`, `#1000`, `#1002`, `#1003`, `#1004`). Frozen `TISC v1.9.0`, `PUBLIC_API_LOCK.json` `4.0.0`, `include/t81/**`, and all active holds are unchanged.

- **Merged on `origin/main` (`56ec261d6`):**
  - **PR `#995`:** CI runner pressure reductions and packaged wheel/binary smoke tests.
  - **PR `#996`:** Agent-facing ergonomics (`t81` console script / `python -m t81`, MCP tool parameter descriptions in `cli/cli/core/mcp_internal/mcp_tool_docs.cpp`, opt-in `t81 hook eval --trit-exit-codes`) and embedded v4.0.0 3D architecture dashboard (`docs/architecture/visualization/`).
  - **PR `#997`:** Governed, scriptable TernaryOS CLI (`t81 ternaryos ...`, `tests/python/test_ternaryos_cli.py`, `tests/cpp/ternaryos_subset_differential_test.cpp`); guest tensor/float/fraction support and signed TernaryOS receipts remain deferred.
- **Unmerged on `fix/eval-correctness` (`bdd7b4541`, not yet on `main`):**
  - **Evaluation-found contract repairs (`17080c2cd`):** Cryptographic receipt verification hardening (`cmd_receipt_elevation.cpp`), CanonFS GC/fsck snapshot manifest awareness, `trace -o`, `policy-test` hash dialect, explicit scaffold labels on unexecuted `t81 ai` surfaces, and `McpClient` `--ternaryos-policy` forwarding.
  - **Local model intake (`#999`, `#1003`):** Local-only `t81 model resolve-hf` (`cli/cli/core/cmd_model_resolve_hf.cpp`) resolving Hugging Face hub cache snapshots without network calls, wired into `examples/ai-and-inference/model-load-canonfs/run_real_hf_tiny_model.sh`.
  - **Opt-in governed inference runners (`#1002`, `#1000`):** Opt-in `llama.cpp` GGUF dispatch (`T81_ENABLE_LLAMA_CPP=OFF` default) and opt-in governed ONNX Runtime runner (`cli/model/onnx_runtime_adapter.{hpp,cpp}`, `T81_ENABLE_ONNX_RUNTIME=OFF` default).
  - **Dual-Rail AVX-512 follow-through (`#1004` for `#555`):** `runtime/vm/dualrail_avx512.cpp` adds AVX-512 VPOPCNTDQ Dual-Rail kernel support with unit coverage (`tests/cpp/dualrail_avx512_kernel_test.cpp`) under governed non-DCP boundaries.
