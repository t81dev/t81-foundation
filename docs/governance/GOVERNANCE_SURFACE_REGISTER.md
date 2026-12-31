# Governance Surface Register

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Governance Surface Register](#governance-surface-register)
  - [Authority](#authority)
  - [Class Definitions](#class-definitions)
    - [Deterministic Core Profile (DCP)](#deterministic-core-profile-dcp)
    - [Governed non-DCP](#governed-non-dcp)
    - [Experimental](#experimental)
    - [Out of Scope](#out-of-scope)
  - [Surface Register](#surface-register)
  - [Immediate Interpretation Rules](#immediate-interpretation-rules)
  - [Promotion Notes](#promotion-notes)
    - [Promotion to Governed non-DCP](#promotion-to-governed-non-dcp)
    - [Promotion to DCP](#promotion-to-dcp)
  - [Current Review Priorities](#current-review-priorities)
  - [Cross-References](#cross-references)

<!-- T81-TOC:END -->


Last Updated: 2026-12-29  
Owner: @t81dev

**Purpose:** one operational source of truth for surface class assignment.

The 2026-12-29 refresh maps paths to the `v4.0.0` layout, leaves every existing class assignment unchanged, and adds the `v4.0.0` control-plane and interface surfaces as Governed non-DCP.

This register classifies major T81 surfaces into exactly one of the classes
defined by
[RFC-0048-deterministic-surface-definition-and-governance-boundaries.md](../../spec/rfcs/RFC-0048-deterministic-surface-definition-and-governance-boundaries.md):

1. Deterministic Core Profile (DCP)
2. Governed non-DCP
3. Experimental
4. Out of scope

## Authority

Classification precedence:

1. `/spec/**`
2. this register plus [DETERMINISM_SURFACE_REGISTRY.md](DETERMINISM_SURFACE_REGISTRY.md)
3. governance/status documents
4. descriptive README text

If a lower-authority document disagrees with this register, the lower-authority
document must be corrected.

## Class Definitions

### Deterministic Core Profile (DCP)

Use only when the surface has:

- normative semantics
- explicit deterministic boundary
- executable proof
- CI enforcement
- merge-blocking regression treatment

### Governed non-DCP

Use when the surface is:

- architecturally important
- policy-bounded or governance-bounded
- evidenced in a limited or scoped way
- not entitled to full deterministic claims

### Experimental

Use when the surface is:

- under active design or validation
- unstable in contract or boundary
- not ready for stability or equivalence claims

### Out of Scope

Use when the behavior is intentionally excluded from deterministic or governance
claims for the current release.

## Surface Register

| Surface | Primary Paths | Class | Current Claim Boundary | Evidence / Notes |
| :--- | :--- | :--- | :--- | :--- |
| Data Types | `runtime/isa/types/`, `include/t81/` | DCP | Verified deterministic core | Frozen core path; canonical encoding and numeric contract tests |
| TISC ISA | `runtime/isa/`, `spec/tisc-spec.md` | DCP | Verified deterministic core | Frozen ISA semantics; freeze-integrity and VM determinism gates |
| T81VM Interpreter | `runtime/vm/` | DCP | Verified deterministic core for interpreter execution | Verified interpreter path only; broader acceleration is outside this class |
| Soft-Float / Deterministic Math | `runtime/isa/types/`, `runtime/isa/math/t81_soft_math/` | DCP | Verified deterministic arithmetic boundary | Soft-float and arithmetic contract tests |
| Canonical Numeric / Wire Encoding | `runtime/isa/types/`, `runtime/isa/binary_io.cpp` | DCP | Verified deterministic binary format | Canonical numeric contract and IO determinism tests |
| T81Lang Frontend / Toolchain | `runtime/lang/frontend/`, CLI compile/build flows | Governed non-DCP | Stable language surface, partial deterministic emission evidence only | Fixture-bounded reproducibility; not a full DCP compiler surface |
| Axion Governance Kernel | `runtime/kernel/axion/`, `spec/axion-kernel.md` | Governed non-DCP | Policy/governance surface with bounded proof | Important and stable in product sense; not a verified deterministic surface as a whole |
| CanonFS | `include/t81/canonfs/`, `runtime/fs/`, `spec/supplemental/canonfs-spec.md` | Governed non-DCP | Deterministic object-store contract with current-release narrowing | RFC-0054 and the RFC-00D1 v1 interchange contract are accepted; not DCP |
| DPE | `include/t81/dpe/`, `runtime/vm/dpe/` | Governed non-DCP | Accepted deterministic execution model outside DCP | Stable implementation, accepted RFC series, evidence bounded to governed scope |
| Benchmark Suite | `research/benchmarks/` | Governed non-DCP | Evidence and performance support surface | Important enforcement/support tool, not itself a DCP execution surface |
| TUI Frontends | `cli/tui/`, `t81 studio`, `t81 agent` | Governed non-DCP | Product-facing UI surface with bounded evidence | Usable, but not a deterministic core surface |
| T81Graph | `include/t81/types/T81Graph.hpp`, `include/t81/cog/v1/` | Governed non-DCP | Implemented graph surface with bounded evidence | Narrow symbolic-runtime subset relocated; whole surface not promoted to DCP |
| Ternary-Native Inference | RFC-0034 / RFC-0037 related runtime and tooling paths | Governed non-DCP | Evidence-backed but broader than current verified boundary | Promotion remains surface-specific |
| Governed FFI | RFC-00B8 / RFC-0036 related paths | Governed non-DCP | End-to-end bridge with bounded evidence | Schema/sandbox/policy hardening still open |
| TernaryOS User Environment | `include/t81/axion/userenv/`, `include/t81/axion/shell/`, `runtime/kernel/axion/userenv/`, `runtime/kernel/axion/shell/` | Governed non-DCP | Accepted RFC-00B9 slice in opt-in TernaryOS build | Stable public boundary extracted from `research/ternaryos/`; still outside DCP |
| Axion OS / TernaryOS Kernel Lane | `research/ternaryos/{hal,kernel,mmu,sched,ipc,dev}/` | Governed non-DCP | Governed experimental kernel track only | CI-enforced epoch parity and boot evidence exist, but whole runtime remains experimental in layout and scope |
| SIMD / SWAR / Alternate Backend Execution Beyond Interpreter Scope | acceleration, JIT, lowering, backend-specific paths | Governed non-DCP | Must inherit equivalence rules; not promoted by implementation alone | Governed by RFC-0042 through RFC-0047 direction |
| Native C++ MCP Control Plane | `cli/cli/core/mcp_server.cpp`, `cli/cli/core/mcp_internal/` | Governed non-DCP | Bounded 17-tool control-plane contract | Accepted RFC-00D8; `tla-verify.yml` and MCP tests |
| Ed25519 Receipts | `runtime/src/crypto/`, `cli/cli/core/cmd_receipt.cpp`, `cli/cli/core/cmd_receipt_elevation.cpp` | Governed non-DCP | Integrity and authenticity of recorded evidence only | Accepted RFC-00D4, RFC-00D6, and RFC-00D9; signing-key lifecycle is unspecified |
| Provider Governance | `runtime/src/provider/` | Governed non-DCP | Governed provider execution with bounded evidence | RFC-00D4 receipt path; `PROVIDER_EXECUTION_CONTRACT_v0.1` remains a draft |
| Python SDK | `sdk/python/t81/` | Governed non-DCP | Contract-bounded SDK interface | `docs/governance/SUBSTRATE_CONTRACTS.json`; modules for draft RFC-00D0 and RFC-00D4-PQC keep their draft status |
| CLI (`t81`) | `cli/cli/core/` | Governed non-DCP | Documented command interface with bounded evidence | `tests/cpp/cli_contract_test.cpp` and `scripts/ci/check_cli_docs_parity.py` |
| Cognitive Tiers | `research/experimental/tiers/`, `research/experimental/tiers/cog/` | Experimental | Experimental only | No whole-surface promotion |
| Hanoi VM | `research/experimental/hanoi/` | Experimental | Experimental only | Alpha maturity; promotion blockers still open |
| Distributed Compute | `research/experimental/distributed/` | Experimental | Experimental only | Non-deterministic by design at current stage |
| Remaining Experimental Headers | `include/t81/experimental/` | Experimental | Experimental only | Must not be treated as stable public contract |
| Examples / Notebooks | `examples/`, `docs/research/notebooks/` | Experimental | Illustrative only | No stability or determinism claim |
| Hosted / External AI adapters | llama.cpp bridge and similar external adapter paths | Governed non-DCP | Practical reproducibility only | Controlled, but outside verified deterministic scope |
| Wall-clock timing | profiling, elapsed time, host clocks | Out of scope | Never deterministic | Must not be represented as part of deterministic guarantees |
| Network timing / packet arrival order | network IO behavior | Out of scope | Never deterministic | Transport timing is excluded from deterministic claims |
| Hardware FPU behavior | host floating-point outside `T81Float` | Out of scope | Never deterministic | Use soft-float deterministic path instead |
| Real-time scheduling | host scheduler timing | Out of scope | Never deterministic | Scheduler latency is excluded from guarantees |
| Unsupported accelerators / hardware-specific execution | unverified device backends | Out of scope | Never deterministic for current release | No implicit promotion by proximity |

## Immediate Interpretation Rules

- Being inside `include/t81/` does not by itself grant DCP status.
- Being outside `research/experimental/` does not by itself grant DCP status.
- Being RFC-accepted does not by itself grant DCP status.
- Build-gated and opt-in surfaces may still be governed non-DCP.
- Experimental code may have tests and still remain experimental.

## Promotion Notes

### Promotion to Governed non-DCP

Requires at minimum:

- explicit boundary
- ownership in governance docs
- evidence that the surface is more than a prototype
- overclaim-safe docs

### Promotion to DCP

Requires at minimum:

- normative semantics
- explicit deterministic boundary
- executable replay/conformance evidence
- CI enforcement
- threat-model coverage
- registry update

## Current Review Priorities

1. Classify the MCP control plane, receipt, and Python SDK surfaces listed below.
2. Complete post-extraction docs and internal cleanup for the RFC-00B9 user-environment boundary.
3. Continued CLI surface pruning so public commands reflect supported classes.
4. Replay-bundle evidence for core governed workflows.

## Cross-References

- [DETERMINISM_SURFACE_REGISTRY.md](DETERMINISM_SURFACE_REGISTRY.md)
- [FROZEN_CORE_PROFILE.md](../status/FROZEN_CORE_PROFILE.md)
- [IMPLEMENTATION_MATRIX.md](../status/IMPLEMENTATION_MATRIX.md)
- [EXTENSION_PROFILE.md](../status/EXTENSION_PROFILE.md)
- [SPEC_AUTHORITY_MODEL.md](SPEC_AUTHORITY_MODEL.md)
- [RFC-0048-deterministic-surface-definition-and-governance-boundaries.md](../../spec/rfcs/RFC-0048-deterministic-surface-definition-and-governance-boundaries.md)
