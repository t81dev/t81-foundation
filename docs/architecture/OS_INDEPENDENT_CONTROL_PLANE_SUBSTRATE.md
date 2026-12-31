# T81 OS-Independent Control-Plane Substrate & Second-Frontier Architecture

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 OS-Independent Control-Plane Substrate & Second-Frontier Architecture](#t81-os-independent-control-plane-substrate-&-second-frontier-architecture)
  - [1. Strategic Posture: The Second Frontier (Cost-to-Outcome)](#1-strategic-posture-the-second-frontier-cost-to-outcome)
  - [2. Settled Layered Architecture](#2-settled-layered-architecture)
  - [3. Core Invariants (Non-Negotiable Across `v4.x`)](#3-core-invariants-non-negotiable-across-`v4x`)
  - [4. Explicitly Gated, Retired, or Parked Tracks](#4-explicitly-gated-retired-or-parked-tracks)

<!-- T81-TOC:END -->


**Status:** Canonical architectural reference (updated 2026-12-30; does not alter `TISC v1.9.0`, `PUBLIC_API_LOCK.json` `4.1.0`, or active research holds).

## 1. Strategic Posture: The Second Frontier (Cost-to-Outcome)

T81 operates on binary host hardware without an existing ternary silicon ecosystem. Empirical results in this repository (`H01`, `H02`, `H03`, `Inv 09-E1`, `H07`, `SCG-08` Option A) establish where software-emulated ternary computation loses on binary CPUs (`10.6×–18.4×` slower on scalar arithmetic and raw compute) and where T81's substrate delivers measurable advantages today:

- **Compact, deterministic, fail-closed control plane (`H07`):** `5.48 MB` binary (`15×` smaller than `Wasmtime + OPA + OpenSSL`), `3.38 MiB` daemon RSS (`12×` smaller), `298 µs` `p99` policy latency (`446 µs` comparator), with in-binary offline-verifiable `Ed25519` receipts (`RFC-00D4`).
- **Native tri-state adjudication (`{-1, 0, +1}`):** `DENY` (`-1`), `QUARANTINE / ESCALATE` (`0`), and `ALLOW` (`+1`) are first-class states verified by TLA+ (`TernaryOSTransactions`, `DpeBatchCommit`, `TernaryOSQuarantineResolution`) rather than ad-hoc boolean flags.
- **Amortized ternary weight representation (`SBDR1T2D`):** Packing `{-1, 0, +1}` weights once at ingest into dual-rail `(P, N)` bitplanes cached in `CanonFS` yields `4×` compression vs INT8 and `16×` vs FP32 without per-instruction scalar emulation.
- **Cost-to-outcome sovereignty (`t81.eval_compare`):** Model-agnostic substitution and Stigler difficulty routing—handle routine work in sub-millisecond deterministic engines (`+1`), escalate only borderline/high-stakes work (`trit=0`) within policy-enforced intelligence ceilings, and reject regressions (`-1`) before swapping providers.

## 2. Settled Layered Architecture

```mermaid
flowchart TD
    L3["Layer 3: OS-Independent Control Plane (Implemented & Verified)<br/>Axion {-1,0,+1} Policy · trit=0 Quarantine · Ed25519 RFC-00D4 Receipts<br/>PathJail Scoped Mounts · 17-Tool MCP Bus (RFC-00D8) · t81 hook eval · t81.eval_compare & PyProviderGovernor"]
    L2["Layer 2: Deterministic Execution & Immutable Provenance (Frozen / Stable)<br/>TISC v1.9.0 · T81VM · DPE Transactions · CanonFS (RFC-00D1 v1 Accepted)<br/>Bounded AI OS-Object Family (assess/route/classify-fixed)"]
    L1["Layer 1: Binary Host Foundation & Bulk Ternary Representation<br/>Linux / macOS / Windows (x86_64 & ARM64) · C++23 & Python SDK (t81==4.1.0)<br/>SBDR1T2D Dual-Rail Bitplanes · SafeTensors/GGUF Model Intake"]
    L4["Gated / Deferred Horizons (NOT Active Production Commitments)<br/>Horizon D Learned Controllers (DEC-004) · RFC-00D0 Networking<br/>H01/10A Physical Silicon (Blocked) · Signed TernaryOS Receipts (Deferred)"]

    L1 --> L2 --> L3
    L3 -. "Explicit Gate / Preregistered Contract Only" .-> L4
```

## 3. Core Invariants (Non-Negotiable Across `v4.x`)

1. **Determinism before convenience:** Bit-exact replay across Linux, macOS, and Windows for `T81VM`, `T3_K`, `T81Lang`, and `CanonFS` content addressing.
2. **Policy before side effects:** `Axion` fail-closed evaluation and `PathJail` containment execute before host materialization or external tool dispatch (`ERR_PLANE_BYPASS_DENIED`).
3. **Sovereign, local provenance:** Traces, model manifests (`t81.model-import.v1`), and signed `RFC-00D4` receipts remain content-addressed in `CanonFS` and verifiable offline without vendor lock-in.
4. **Least-intelligence routing:** Routine scoped tasks stay on deterministic or local-small tiers; `trit=0` serves as the explicit escalation or human-quarantine boundary.

## 4. Explicitly Gated, Retired, or Parked Tracks

- **Frozen contracts:** `TISC v1.9.0`, `PUBLIC_API_LOCK.json` (`4.1.0`), `SUBSTRATE_CONTRACTS.json` (`4.1.0`), `RFC-00D1` v1 JSON interchange, `RFC-00D4` Ed25519 receipts, `RFC-00D6` state-transition contract, `RFC-00D8` MCP envelope, `RFC-00D9` capability elevation, and `RFC-00E1` arithmetic evaluation contract.
- **Retired stops:** `F01` M1–M6 (`STOP`), `T81-AIOPT-001` M2 (`EXECUTION_BLOCKED`), `AXION-AI-001` inactive drafts `#789`–`#791` (archived).
- **External-trigger / fresh-contract blocks:** `H01` / Investigation 10A (external matched 3-state device data), `SCG-08` Campaign Option B (unauthorized; requires a fresh preregistered contract), `Horizon D` Plane 2/3 controllers (`DEC-004` measured CI win over static fallbacks), `RFC-00D0` full networking (narrow service-descriptor resolver only when justified).
