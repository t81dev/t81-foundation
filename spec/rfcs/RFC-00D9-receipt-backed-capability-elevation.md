# RFC-00D9: Receipt-Backed Capability Elevation

* **RFC Number:** RFC-00D9
* **Title:** Receipt-Backed Capability Elevation
* **Author:** T81 Control Plane & Governance Architecture
* **Status:** Accepted (Governed non-DCP; ratified 2026-12-08; formally verified by TLA+ `TernaryOSCapabilityElevation.tla` in CI and verified end-to-end by `t81_rfc00d9_capability_elevation_test`)
* **Created:** December 2026
* **Accepted:** 2026-12-08
* **Category:** Standards Track / Control Plane Authorization

---

## 1. Abstract

Autonomous agents operating under `Axion` `.apl` policies start in a default-deny posture (`allow-path:src/**`, `defer-path:config/**`). This specification defines a disciplined, fail-closed mechanism to grant **time-bounded, use-bounded, subtree-bounded** capability elevation backed by Ed25519-signed CanonFS receipts without weakening `axion_root.apl` or permitting agent self-escalation.

**Public API Impact:** Zero mutations to `include/t81/**/*.hpp` (`PUBLIC_API_LOCK.json` `3.0.0`) or frozen `TISC v1.9.0` opcodes.

---

## 2. Terminology and Conformance

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in RFC 2119.

### Non-Goals
- Permitting agents to self-mint or auto-escalate capabilities based on accumulated `+1` receipts.
- Overriding explicit `deny-path:` rules or the immutable `axion_root.apl` policy root.

---

## 3. Non-Negotiable Security Invariants

1. **NoSelfMintedElevation:** Every grant MUST be co-signed offline by a distinct operator identity (`approver_id != agent_id`). Self-minting fails closed with `ERR_SELF_MINT_DENIED`.
2. **ImmutablePolicyRootScope:** A grant `scope_glob` MUST be relative, bounded (no `..` or absolute paths), and MUST NEVER match `axion_root.apl` (including wildcard patterns such as `**`). Violations fail closed with `ERR_UNSAFE_SCOPE_GLOB`. Explicit `deny-path:` rules always take precedence over elevation grants.
3. **PolicyBindingAndBudget:** Every grant MUST pin `parent_policy_sha3_512` (the `SHA3-512` digest of the active `axion_root.apl`) and declare `max_uses >= 1` (and optional `expires_utc`):
   - Rotating `axion_root.apl` immediately invalidates prior grants (`ERR_ELEVATION_POLICY_DRIFT`).
   - Elapsed `expires_utc` fails closed (`ERR_ELEVATION_EXPIRED`).
   - Each elevated `t81.tx_commit` seals `"elevation_grant_ref"` inside its signed `t81.provider.evidence.v1` receipt in the CanonFS ledger; once verified committed uses reach `max_uses`, subsequent verification, preflight, and commit attempts fail closed (`ERR_ELEVATION_BUDGET_EXHAUSTED`).
4. **RevocationMonotonicity:** A signed `t81.capability-revocation.v1` receipt referencing `grant_canonfs_ref` in the CanonFS ledger permanently invalidates the grant fail-closed (`ERR_ELEVATION_REVOKED`).

---

## 4. Normative CLI & MCP Surface

- **Offline Operator CLI (`cli/cli/core/cmd_receipt_elevation.{hpp,cpp}`):**
  - `t81 receipt grant-elevation --agent-id <id> --scope-glob <glob> --policy <apl> [--ledger <dir>] [--key <priv.pem>] [--approver <id>] [--max-uses <N>] [--expires-utc <iso>] [--require-distinct-approver] [--json]` → emits signed `t81.capability-elevation.v1` into CanonFS.
  - `t81 receipt revoke-elevation --grant-ref <hex64> [--ledger <dir>] [--key <priv.pem>] [--approver <id>] [--reason <text>] [--json]` → emits signed `t81.capability-revocation.v1` into CanonFS.
  - `t81 receipt verify-elevation --grant-ref <hex64> --policy <apl> [--ledger <dir>] [--now-utc <iso>] [--json]` → returns `t81.capability-elevation-verify.v1` with `uses_consumed`, `max_uses`, and `revoked` status (exit `0` only if all invariants hold).
- **MCP Integration (`cli/cli/core/mcp_server.cpp`):**
  - `t81.policy_preflight` accepts optional `elevation_grant_ref`, `ledger_dir`, `agent_id`, and `now_utc`, elevating matching `Defer`/default-deny paths (`OK_ELEVATED`) and reporting `elevation_status` (`valid`, `code`, `scope_glob`, `uses_consumed`, `max_uses`).
  - `t81.tx_commit` accepts optional `elevation_grant_ref`, `ledger_dir`, and `now_utc`, verifies the grant fail-closed, commits matching elevated paths, and records `"elevation_grant_ref"` inside the signed `t81.provider.evidence.v1` commit receipt in the CanonFS ledger.

---

## 5. Formal & Automated Verification Anchors

- **Formal TLA+ Specification:** `spec/formal/TernaryOSCapabilityElevation.tla` & `spec/formal/TernaryOSCapabilityElevation.cfg` (TLC-verified in `.github/workflows/tla-verify.yml` across `TypeOK`, `NoSelfMintedElevation`, `RevocationMonotonicity`, `ImmutablePolicyRootScope`, `PolicyBindingAndBudget`).
- **Automated CTest Suite:** `t81_rfc00d9_capability_elevation_test` (`tests/python/test_rfc00d9_capability_elevation.py`) verifying self-mint refusal, unsafe scope refusal, policy-drift invalidation, expiry, permanent revocation, `t81.policy_preflight` integration, `t81.tx_commit` integration, and ledger-counted `max_uses` budget exhaustion.
