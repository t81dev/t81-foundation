# T81 Architecture — Governed Deterministic Ternary Runtime

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 Architecture — Governed Deterministic Ternary Runtime](#t81-architecture-—-governed-deterministic-ternary-runtime)
  - [1. Overview](#1-overview)
  - [2. Architectural Thesis](#2-architectural-thesis)
  - [3. Layer Stack](#3-layer-stack)
  - [4. Binary Host Boundary](#4-binary-host-boundary)
  - [5. Core Machine Model](#5-core-machine-model)
  - [6. Instruction Set Model](#6-instruction-set-model)
  - [7. Determinism Model](#7-determinism-model)
  - [8. Fault Model](#8-fault-model)
  - [9. Governance Model (Axion)](#9-governance-model-axion)
  - [10. CanonFS, Ed25519 Receipt DAGs, and Artifact Model](#10-canonfs-ed25519-receipt-dags-and-artifact-model)
  - [11. AI Runtime, Control Plane, and Four-Plane Stratification](#11-ai-runtime-control-plane-and-four-plane-stratification)
  - [12. Ternary Semantics](#12-ternary-semantics)
  - [13. Backend and Equivalence Model](#13-backend-and-equivalence-model)
  - [14. Surface Classification](#14-surface-classification)
  - [15. TernaryOS / Peripheral Systems](#15-ternaryos--peripheral-systems)
  - [16. Relation to Host and Future Hardware](#16-relation-to-host-and-future-hardware)
  - [17. Verification and Conformance](#17-verification-and-conformance)
  - [18. What T81 Is Not](#18-what-t81-is-not)
  - [19. The Load-Bearing Thesis](#19-the-load-bearing-thesis)
  - [20. Final Architectural Summary](#20-final-architectural-summary)
  - [Appendix: Architectural One-Sentence Definition](#appendix-architectural-one-sentence-definition)

<!-- T81-TOC:END -->


Status: Active (Architectural narrative aligned with `v4.1.0`)  
Last Verified (UTC): 2026-12-30  
Related Canonical Sources: [`OVERVIEW.md`](./OVERVIEW.md) · [`SUBSTRATE_ECOSYSTEM_BOUNDARY.md`](./SUBSTRATE_ECOSYSTEM_BOUNDARY.md) · [`AI_OS_STRATIFIED_BLUEPRINT.md`](./AI_OS_STRATIFIED_BLUEPRINT.md) (*Planned / Design Target — Horizon D*) · [`CURRENT_STATE.json`](../ai-context/CURRENT_STATE.json)

`origin/main` `d9d27885` is the `v4.0.0` substrate/ecosystem separation (advanced on `origin/main` to `56ec261d6` through `#995`–`#997`, adding agent-friction fixes and the governed TernaryOS CLI). The sections below describe the architecture narratively and were refreshed on 2026-12-30. The current layer snapshot is [`OVERVIEW.md`](./OVERVIEW.md). What stays in this repository, and what belongs in a downstream repository on `t81>=4.0.0,<5.0.0`, is [`SUBSTRATE_ECOSYSTEM_BOUNDARY.md`](./SUBSTRATE_ECOSYSTEM_BOUNDARY.md). Tag `v4.0.0` is `d9d27885`, and PyPI serves `t81==4.0.0`. Frozen `TISC v1.9.0` and the active research holds are unchanged.

## 1. Overview

T81 is an experimental, deterministic, policy-gated runtime for auditable computation, AI inference, and agent control. It operates as a ternary-native execution model built atop binary hardware substrates. The system is designed to provide bit-for-bit reproducible execution traces on its verified determinism surfaces, enforcing governance and policy *before* side effects occur, and treating execution artifacts as immutable, content-addressed records.

While T81 includes an in-progress guest operating system and bare-metal kernel effort (TernaryOS), its current, most stable realization is as a specialized runtime environment. The architecture is defined by its rigorous constraints: it abandons broad binary compatibility and host-dependent undefined behavior in favor of an auditable, ternary-semantic, cryptographically anchored execution envelope.

## 2. Architectural Thesis

The architectural thesis of T81 is that **if an AI system cannot be reproduced, governed, and audited, it should not be trusted to act.**

T81 asserts that determinism and governance cannot be bolted onto an existing operating system or execution engine as an afterthought; they must be properties of the instruction set architecture (ISA) and the runtime itself. T81's thesis is that by shifting execution into a canonical, balanced-ternary data domain and gating every privileged operation through a fail-closed policy engine (Axion) before execution, execution behavior and artifact identity can be checked and replayed within the verified surfaces. Content identity does not establish the truth of provenance.

Determinism in T81 is load-bearing. Without determinism, Axion policy verdicts and CanonFS trace hashes could not be reproduced and compared. Reproducibility is not merely a debugging convenience—it is the constitutional foundation of the system's security and governance models.

## 3. Layer Stack

T81 is structured as a strict hierarchy of semantic layers. Higher layers depend entirely on the deterministic contracts provided by lower layers.

```text
+-------------------------------------------------------------+
|            MCP Control Plane, CLI, and Python SDK           |
|    (17-tool MCP server, hook eval, receipts, t81==4.1.0)    |
+-------------------------------------------------------------+
|               Cognitive Tiers (Experimental)                |
|  (Tier 4+: Analytic Reasoning, Tier 5: Metareasoning)       |
+-------------------------------------------------------------+
|                 Axion Governance Kernel                     |
|  (Policy enforcement, trace auditing, capability gating)    |
+-------------------------------------------------------------+
|                      T81Lang / FFI                          |
|  (Agentic constructs, type canonicalization, AST emission)  |
+-------------------------------------------------------------+
|                      T81VM Interpreter                      |
|  (Deterministic step execution, bounds checks, DPE)         |
+-------------------------------------------------------------+
|                        TISC ISA                             |
|  (Ternary instruction vocabulary, opcode decoder)           |
+-------------------------------------------------------------+
|      Ternary Data Types / Base-81 Arithmetic (CanonFS)      |
|  (T81BigInt, T81Float, T81Fraction, 2-bit Packed Trits)     |
+-------------------------------------------------------------+
|             Binary Host Execution Substrate                 |
|  (x86_64 / AArch64 CPUs, SWAR / SIMD kernels, OS host)      |
+-------------------------------------------------------------+
```

## 4. Binary Host Boundary

T81 is a ternary semantic architecture executed on binary hardware. This is an intentional architectural layer, not a compromise. No native ternary hardware exists today, and T81 does not wait for it.

The **binary host execution boundary** is defined by the translation of canonical balanced-ternary semantics into efficient binary operations using 2-bit packed trits (00 = 0, 01 = +1, 11 = -1) and SIMD Within A Register (SWAR). Operations on these packed trits use SWAR techniques on x86 and ARM processors while preserving bit-exact ternary results. Measured software ternary arithmetic is slower than native binary arithmetic on these hosts (see §14). The host is strictly a dumb execution substrate; all semantic meaning, carry propagation, and overflow policies are governed by the T81 runtime and the canonical arithmetic law defined in RFC-0049, not the host's native ALUs.

## 5. Core Machine Model

The T81 core machine model is a deterministic, stack-based, and register-windowed virtual machine defined as a state transition function.

The abstract machine state `STATE` is formally notationed as:

`STATE = (R, PC, SP, FLAGS, MEM, META)`

Where:
- `R`: The register file, consisting of `R0` (hardwired zero), `R1-R74` (general purpose), and the Axion System Window `R75-R80` (Global Tick, Lineage Hash, active policy mask, etc.).
- `PC`: Program Counter.
- `SP`: Stack Pointer.
- `FLAGS`: Condition flags encoded as a canonical ternary value (NEG=-1, ZERO=0, POS=+1).
- `MEM`: Memory segments securely partitioned into `CODE`, `STACK`, `HEAP`, `TENSOR`, and `META`.
- `META`: Axion-visible metadata, tracing logs, and fault history.

The T81VM evolves this state by applying the TISC instruction at `PC`. Invalid transitions map to explicit traps.

## 6. Instruction Set Model

The Ternary Instruction Set Computer (TISC) provides the vocabulary for the machine model. `TISC v1.9.0` has 209 registered opcodes, with `0–173` frozen. It defines how state transitions occur. TISC opcodes are functionally partitioned into three distinct classifications:

1. **Host-Analogous Scaffolding**
   These are instructions that look like classical binary CPU operations but are strictly redefined to preserve ternary canonical semantics.
   *Examples:* `ADD`, `SUB`, `JMP`, `LOAD`, `STORE`, `PUSH`, `POP`. They manage basic control flow and memory, acting as the structural scaffolding of the runtime.

2. **VM-Lifted Composites**
   These are higher-order semantic operations that elevate complex data structures into primitive ISA instructions to guarantee determinism.
   *Examples:* `MAKE_OPTION_SOME`, `RESULT_UNWRAP_OK`, `CHKSHAPE`. These instructions prevent divergent memory layouts by forcing structural data to pass through canonical VM pool allocations and handle deduplication.

3. **Genuinely T81-Native Semantic Instructions**
   These are instructions that have no direct parallel in classical binary ISAs. They exploit ternary logic or serve the specialized AI/Governance thesis of T81.
   *Examples:* `TNOT`, `TAND` (Ternary logic), `TWMATMUL`, `TQUANT`, `TATTN`, `TACT` (Ternary-weight native inference and scaled dot-product attention), `AXREAD`, `AXSET`, `AXVERIFY` (Axion policy syscalls), and `AGENT_INVOKE`.

## 7. Determinism Model

Determinism in T81 is a load-bearing architectural pillar, scoped to the surfaces in [`DETERMINISM_SURFACE_REGISTRY.md`](../governance/DETERMINISM_SURFACE_REGISTRY.md). On those surfaces, identical inputs must produce identical traces and identical final states across verified environments (e.g., Linux x86_64, macOS ARM64).

This model enforces:
- **Canonicalization:** Every value has exactly one valid representation. Un-normalized fractions or BigInts with leading zeros trigger decode faults.
- **Backend Equivalence (RFC-0042):** Any optimization (e.g., SWAR, SIMD, JIT) must produce results bit-for-bit identical to a canonical scalar oracle.
- **Zero Undefined Behavior:** Invalid memory accesses or opcodes do not result in silent corruption; they map to deterministic, canonical reason strings and halt normal execution.

Without determinism, a cryptographic hash of a runtime trace (CanonHash81) could not be reproduced to check that execution followed an Axion policy.

## 8. Fault Model

T81 utilizes an explicit, deterministic fault model. It abandons "undefined behavior." When an invariant is broken, the VM immediately transitions into a fault state.

Faults are classified categorically:
- `DecodeFault`: Malformed opcodes or uncanonical data.
- `BoundsFault`: Illegal memory access (e.g., crossing segment boundaries).
- `SecurityFault`: Unprivileged access to the Axion System Window or unapproved policy gates.
- `TierFault`: Exceeding the cognitive or recursion complexity allowed by the current tier.
- `ShapeFault`: Tensor dimension mismatch.

Faults are reported as explicit `Trap` values (`include/t81/vm/traps.hpp`) and stop normal execution. Quarantine and rollback of agent changes are handled by the MCP transaction path.

## 9. Governance Model (Axion)

The Axion Governance Kernel sits architecturally above the T81VM. It does not execute user code; it supervises *how* code executes. Axion is a policy enforcement engine that intercepts execution *before* side effects occur.

Axion matters architecturally because it evaluates constraints synchronously at the opcode level, before the guarded effect. Every `AXSET`, `AXREAD`, `AGENT_INVOKE`, and `WLOAD` instruction halts the VM until Axion verifies the action against the active policy profile (e.g., checking `allowed-tensor-hashes` or `max-recursion`). With a policy configured, it provides a fail-closed, pre-side-effect enforcement posture. An interpreter created without an engine uses the allow-all default engine.

## 10. CanonFS, Ed25519 Receipt DAGs, and Artifact Model

CanonFS is the deterministic, content-addressed storage subsystem. It is deeply integrated into the VM memory model and Axion tracing.

CanonFS matters architecturally because a deterministic runtime is useless if the input artifacts (weights, models, policies) can be silently altered. CanonFS enforces immutable object identity using `SHA3-512` / `CanonHash81` (`K* = 0` pre-packed `SBDR1T2D` weights and the accepted RFC-00D1 v1 foreign-filesystem interchange, with `#914` binding `provenance.source_sha3_512` across `classify-fixed` and receipt handoffs). When a model is loaded via `WLOAD` or `TLOADHASH`, the VM and Axion ensure the cryptographic identity of the tensor strictly matches the approved policy profile. Post-Wave 5 execution traces, `t81.provider.evidence.v1` receipts, and `RFC-00D4`/`00D6` receipt DAGs are sealed with native C++23 Ed25519 signatures (`runtime/src/crypto/ed25519_bundle.cpp`) and can be exported as atomic, offline-verifiable forensic bundles via `t81 receipt export`. Content identity verifies byte integrity and tamper resistance; it does not by itself establish the external truth or authenticity of provenance.

## 11. AI Runtime, Control Plane, and Four-Plane Stratification

T81 treats AI inference and agent governance not as opaque black boxes, but as first-class audited surfaces.

- **ISA & Regime Execution:** Lifting `TWMATMUL`, `QMATMUL`, and `TATTN` into `TISC v1.9.0` allows `Axion` to inspect tensor shapes, provenance hashes, and activation limits per instruction, backed by Dual-Rail `(P, N)` `SBDR1T2D` kernels, chunked 2B BitNet streaming (`--chunk-bytes`), and empirical `R0`–`R4` regime routing (including Apple Metal `R3` dispatch and single-thread `x86_64` AVX2 `R1` SIMD). Sprints 1–3 on `cursor/self-hosting-ternary-ai` (merged via #925) add `Tier5 -> Tier6` (`72,171` shape ceiling), non-canonical host-float transformer fast paths alongside `canonical_fixed_authoritative()`, `t81 vm run --canonfs-root --verify-determinism --json`, and `cli/auto_quantize_gate.py`.
- **Native C++ MCP & DPE Airlock:** The standalone 17-tool native C++ MCP server (`t81 mcp init`/`serve`; compact framing specified by accepted [`RFC-00D8`](../../spec/rfcs/RFC-00D8-mcp-compact-envelope.md)) enforces `--root` path jailing, `DPE`+`MCP` transactional isolation (`tx_begin`/`tx_commit`/`tx_abort`, verified by TLA+ `DpeBatchCommit`), immutable `axion_root.apl` protection, and KEV/advisory fail-closed gating. `t81 hook eval` exposes the same path and command rules to coding agents, and the `t81==4.0.0` Python SDK drives the server through `McpClient`. Via #925 (merged from `cursor/self-hosting-ternary-ai`), `t81.tx_commit` enforces `require-prog-sha3-512:` program pinning and `sbdr_path` `SBDR1T2D` weight mounting, `t81.verify_subgraph`/`t81.run_subgraph` validate `.tisc` `Program` archives, and `sdk/python/t81/tisc_codegen.py` + `examples/self-hosting-loop/bootstrap_loop.py` close a bounded verify-and-repair / peephole+guard-fusion compiler loop without modifying `include/`.
- **Four-Plane Stratified Target (`AI_OS_STRATIFIED_BLUEPRINT.md`):** Implemented deterministic policy (`Plane 1`), hybrid reconciliation/MCP (`Plane 3`), and content-addressed/enclave persistence (`Plane 0`) establish the deterministic guardrails required before any future advisory-only neural OS helpers (`Plane 2`, Horizon D, `< 100 MB` RSS cap — *Planned / Design Target*, not currently implemented) may propose state transitions.

## 12. Ternary Semantics

Ternary representation (trits: -1, 0, +1) provides mathematical symmetry, removing the sign-bit asymmetry inherent in binary two's-complement arithmetic. This allows multiplication-free dot products using conditional additions and subtractions.

However, **ternary alone is not enough to make T81 unique**. A ternary CPU without determinism, without immutable storage, and without an inline policy engine would simply be an architectural curiosity. Ternary semantics are the representation under study. The governance (Axion) and bit-exact reproducibility applied over that substrate are the focus of the runtime.

## 13. Backend and Equivalence Model

To run ternary-native concepts efficiently on binary hardware, T81 uses a tiered backend dispatch model (Scalar -> SWAR -> SIMD AVX2/NEON).

The Backend Equivalence Model (RFC-0042) explicitly forbids silent semantic drift. Any accelerated backend (such as a JIT lowering pass or an explicit vector opcode implementation) must produce results identical to the canonical scalar oracle. If a higher-tier backend cannot satisfy the equivalence contract for a given operand size, it deterministically falls back to a verified lower-tier execution path.

## 14. Surface Classification

The repository clearly delineates the maturity of its architectural surfaces and preserves all active research holds (`F01-HOST-BOLQ-v1` `M1–M6 STOP`, `SCG-08` Option A closed / Option B unauthorized, `H01` / Investigation 10A `BLOCKED`, `AXION-AI-001` archived/inactive, and `T81-AIOPT-001 M2` `EXECUTION_BLOCKED`) and negative empirical findings (`10.6×` slower software tryte addition, `75.3%` INT8 in-cache MatVec, `cpu_dualrail_unpack`):

- **Frozen:** The core `TISC v1.9.0` ISA opcodes (`0–173`), canonical Data Types, and the public C++ API headers locked under `docs/governance/PUBLIC_API_LOCK.json` (`4.1.0`).
- **Stable (Bounded Research Runtime):** The `T81VM` interpreter, `Axion` fail-closed policy engine, `CanonFS` content-addressed store + `RFC-00D1` interchange, native C++23 Ed25519 `RFC-00D4`/`00D6` receipt sealing and `t81 receipt export`, the 17-tool native C++ MCP + `DPE` transactional control plane with KEV/advisory fail-closed gating, and the `t81==4.1.0` Python SDK. These surfaces are tested within the bounds of the Determinism Surface Registry; this classification does **not** constitute a production-readiness claim.
- **Experimental / Stubbed:** Headless AArch64 `TernaryOS` enclave (`t81 enclave run`), the TCP/IP stack (`RFC-00D0`), higher-order Cognitive Tiers (Tier 4+), and hypothetical native ternary hardware interop (`RFC-0055`).
- **Planned / Design Target (Horizon D):** Advisory-only Plane 2 neural OS helpers codified in [`AI_OS_STRATIFIED_BLUEPRINT.md`](./AI_OS_STRATIFIED_BLUEPRINT.md); not currently implemented.

## 15. TernaryOS / Peripheral Systems

TernaryOS represents an effort to boot T81 directly on bare metal (e.g., via AArch64 EFI), bypassing Linux or macOS entirely.

While the OS path is real—evidenced by the functional QEMU boot sequences and EL0/EL1 exception handling—it is **not necessarily the architectural center of the project.** T81 is overwhelmingly **runtime-first**. The OS effort acts as an aspirational capstone, aiming to provide a completely uncompromised, ground-up host for the runtime. However, the most immediate, load-bearing value of T81 exists in its runtime lane: executing governed inference over existing host operating systems using CanonFS and Axion.

## 16. Relation to Host and Future Hardware

Today, T81 relies on the host OS strictly for memory allocation, basic file I/O, and CPU time. T81 treats the host as an execution substrate and does not claim isolation from a compromised host.

In the future, T81 defines explicit hardware interop contracts (RFC-0055) for hypothetical native ternary hardware targets. Any such hardware must conform to the semantic authority of the TISC ISA. The hardware must map strictly to T81's trap model, memory isolation rules, and Axion visibility. If a hardware accelerator changes the semantic result of an inference operation, it is classified as non-compliant and forbidden from the DCP surface.

## 17. Verification and Conformance

Verification is enforced continuously through the Spec-as-Executable Conformance Model. Determinism is validated by hashing the trace outputs of the VM across different architectures (Linux x86_64 vs. ARM64). Executable conformance suites under `spec/conformance/` cover the data types, TISC, T81VM, Axion, cognitive tiers, and AI surfaces. Coverage is limited to those suites and the repository tests.

## 18. What T81 Is Not

- **T81 is not a microkernel replacement for Linux.** It does not attempt to be a general-purpose desktop operating system for legacy binary applications.
- **T81 is not just an esoteric math experiment.** Balanced ternary is a representation under investigation alongside deterministic execution and policy governance.
- **T81 is not hardware.** It is a software runtime that emulates a governed ternary machine on commodity silicon.

## 19. The Load-Bearing Thesis

The strongest, most vital part of the project is the **Deterministic VM integrated with the Axion Policy Engine and CanonFS.** This triad lets a user run a bounded computation, check the hashes of the weights it loaded, evaluate a policy before guarded operations, and record a reproducible, hash-identified trace of that execution.

Conversely, the bare-metal kernel and OS ambitions are currently broad but fragile. While conceptually aligned with the project's goals, they risk appearing as duplicated infrastructure (rebuilding page tables, drivers, and schedulers) unless the true differentiators—the runtime governance and ternary inference lanes—remain foregrounded.

## 20. Final Architectural Summary

T81 is a constrained experimental runtime for governed computation. It executes a deterministic, ternary-native ISA, enforces Axion policy before guarded side effects, and identifies artifacts by content hash. Its reproducibility claims apply to the verified determinism surfaces, and no comparative advantage over conventional runtimes is asserted here.

---

## Appendix: Architectural One-Sentence Definition

T81 is an experimental ternary-native virtual machine and policy engine that provides bit-exact reproducible execution on verified surfaces and enforces policy before guarded side effects.