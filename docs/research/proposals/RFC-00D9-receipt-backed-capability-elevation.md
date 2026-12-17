# RFC-00D9: Receipt-Backed Capability Elevation (Draft / Design-Led)

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [RFC-00D9: Receipt-Backed Capability Elevation (Draft / Design-Led)](#rfc-00d9-receipt-backed-capability-elevation-draft--design-led)
  - [1. Problem Statement](#1-problem-statement)
  - [2. Non-Negotiable Security Invariants](#2-non-negotiable-security-invariants)
  - [3. Proposed Workflow (Target `v2.5.0`)](#3-proposed-workflow-target-`v250`)

<!-- T81-TOC:END -->


- **Status:** Superseded by Accepted Spec [`spec/rfcs/RFC-00D9-receipt-backed-capability-elevation.md`](../../../spec/rfcs/RFC-00D9-receipt-backed-capability-elevation.md) (ratified 2026-12-08; this file is retained as the historical draft seed)
- **Date:** 2026-12-08
- **Related:** `RFC-00D4` (Ed25519 Receipts), `RFC-00D8` (Accepted MCP Envelope), `DEC-004` (Advisory-Only Agent Boundary)
- **Implementation & Verification:** `cli/cli/core/cmd_receipt_elevation.{hpp,cpp}`, `cli/cli/core/mcp_server.cpp` (`t81.policy_preflight`, `t81.tx_commit`), `spec/formal/TernaryOSCapabilityElevation.tla`, and CTest `t81_rfc00d9_capability_elevation_test`.

## 1. Problem Statement

Autonomous agents operating under `Axion` `.apl` policies start in a default-deny posture (`allow-path:src/**`, `defer-path:config/**`). Over time, an agent may accumulate a verifiable history of clean `+1` receipts and human-approved `trit=0` quarantines in a narrow subtree. Teams want a disciplined path to grant **time-bounded, subtree-bounded** capability elevation without permanently weakening `axion_root.apl`.

## 2. Non-Negotiable Security Invariants

1. **Zero Self-Minting:** An agent may *propose* an elevation request citing prior `receipt_canonfs_ref` evidence, but may **never** self-authorize or auto-escalate based on accumulated `+1` counts (prevents "boiling-the-frog" trust escalation).
2. **Offline Human Co-Signature:** Every active elevation grant MUST be a signed `RFC-00D4` receipt (`schema: "t81.capability-elevation.v1"`) co-signed by a distinct human operator key (`--require-distinct-approver`).
3. **Strict Bounding & Expiry:** Every elevation grant MUST specify:
   - `agent_id`
   - `scope_glob` (strictly narrower than `--root`, never matching `axion_root.apl`)
   - `max_uses` and/or `expires_utc`
   - `parent_policy_sha3_512` (automatically invalidated if `axion_root.apl` changes)
   - `supporting_receipt_refs` (verified Ed25519 receipts justifying the request)
4. **Immediate Revocation:** A signed `t81.capability-revocation.v1` receipt referencing the grant's `receipt_canonfs_ref` immediately invalidates the elevation fail-closed.

## 3. Proposed Workflow (Target `v2.5.0`)

1. Agent calls read-only `t81.policy_preflight` and `t81.receipt_inspect` to assemble a bounded elevation proposal referencing verified `receipt_canonfs_ref`s.
2. Human operator reviews and signs offline via `t81 receipt grant-elevation ... --key operator.pem --require-distinct-approver`.
3. `Axion` evaluates the grant only when its `parent_policy_sha3_512` matches the active `axion_root.apl`, the expiry/use budget is unexpired, and no revocation receipt exists in the CanonFS ledger.
4. Formal verification: TLA+ safety specification [`spec/formal/TernaryOSCapabilityElevation.tla`](../../../spec/formal/TernaryOSCapabilityElevation.tla) (`NoSelfMintedElevation`, `RevocationMonotonicity`, `ImmutablePolicyRootScope`, `PolicyBindingAndBudget`) authored and wired into [`.github/workflows/tla-verify.yml`](../../../.github/workflows/tla-verify.yml) prior to runtime implementation.
