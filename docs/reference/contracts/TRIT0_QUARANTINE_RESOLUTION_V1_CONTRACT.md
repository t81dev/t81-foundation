# Trit=0 Quarantine Resolution v1 Contract

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Trit=0 Quarantine Resolution v1 Contract](#trit=0-quarantine-resolution-v1-contract)
  - [Authority Boundary](#authority-boundary)
  - [Supported Operations](#supported-operations)
  - [Schema Identifiers](#schema-identifiers)
  - [Fail-Closed Preconditions](#fail-closed-preconditions)
  - [Atomicity & Zero-Orphan Guarantees](#atomicity-&-zero-orphan-guarantees)
  - [Inspector Correlation & Conflict Detection](#inspector-correlation-&-conflict-detection)
  - [Formal Model](#formal-model)

<!-- T81-TOC:END -->


This document is the authoritative contributor-facing contract for closed-loop
resolution of deferred (`trit = 0`) MCP airlock mutations (`t81.quarantine.v1`).

It defines what operators, verifiers, and thin SDK clients may rely on today
without reading implementation files. This contract operates strictly within
Planes 3 and 0 over the existing frozen boundaries (`include/t81/**/*.hpp`,
`TISC v1.9.0`, `PUBLIC_API_LOCK.json` `v2.3.1`, `DEC-004`, and all active
research holds including `AXION-AI-001` `HD01–HD06`).

## Authority Boundary

- Resolution (`0 → +1` approval or `0 → -1` rejection) is an **operator CLI
  operation** (`t81 receipt approve` / `t81 receipt reject`), never an
  agent-callable write tool in `t81 mcp serve`.
- Local `--key <priv.pem>` and `--require-distinct-approver` flags enforce
  operator key-custody separation against the parent `trit = 0` receipt's
  `public_key_pem`. They do **not** select an `AXION-AI-001` authority model.

## Supported Operations

```text
t81 receipt approve --quarantine <64-hex> --root <dir>
                    [--ledger <dir>] [--key <priv.pem>] [--approver <id>]
                    [--reason <text>] [--require-distinct-approver] [--json]

t81 receipt reject  --quarantine <64-hex>
                    [--ledger <dir>] [--key <priv.pem>] [--approver <id>]
                    [--reason <text>] [--require-distinct-approver] [--json]
```

`t81 receipt inspect` (`t81.receipt-inspect.v1`) correlates each
`t81.quarantine.v1` manifest with verified `action_type: "receipt.resolve"`
child receipts in the ledger.

## Schema Identifiers

- Quarantine manifest (produced by `t81.tx_commit` on `trit = 0`): `t81.quarantine.v1`
- Resolution CLI result JSON: `t81.receipt-resolve.v1`
- Chained child receipt persisted in CanonFS: `t81.provider.evidence.v1`
  - `meaning.action_type`: `"receipt.resolve"`
  - `meaning.resolution`: `"approved"` or `"rejected"`
  - `evidence.parent_receipt_ref`: `<64-hex parent trit=0 receipt CanonFS ref>`
  - `evidence.quarantine_canonfs_ref`: `<64-hex quarantine manifest CanonFS ref>`
  - `evidence.transition_verdict_trit`: `1` (`"approved"`) or `-1` (`"rejected"`)
  - `evidence.state_c_ref`: `<state_c_sha3_512>` (`"approved"`) or `null` (`"rejected"`)

## Fail-Closed Preconditions

All preconditions are evaluated before mutating any workspace file or sealing a
child receipt:

| Error Code | Condition | Workspace Mutation |
| :--- | :--- | :--- |
| `ERR_INVALID_ARGS` | Missing/invalid `--quarantine` (must be 64 hex) or missing `--root` for `approve` | None |
| `ERR_INVALID_APPROVER_KEY` | `--key` file unreadable or invalid PKCS#8 Ed25519 PEM | None |
| `ERR_LEDGER_CORRUPT` | Ledger directory unreadable or any `.blk` object fails CanonFS integrity check | None |
| `ERR_QUARANTINE_NOT_FOUND` | Quarantine ref not found or not a `t81.quarantine.v1` manifest | None |
| `ERR_PARENT_RECEIPT_INVALID` | No Ed25519-verified `trit = 0` parent receipt references this quarantine ref | None |
| `ERR_QUARANTINE_ALREADY_RESOLVED` | Any `receipt.resolve` child receipt already exists for this quarantine ref (single-resolution invariant) | None |
| `ERR_APPROVER_SAME_AS_PROPOSER` | `--require-distinct-approver` set and approver Ed25519 public key equals parent receipt public key | None |
| `ERR_QUARANTINE_BLOB_INVALID` | Empty/duplicate entries, unsafe relative path, missing/corrupt CanonFS blob, or blob SHA3-512 != `after_sha3_512` | None |
| `ERR_ROOT_ESCAPE` | `--root` invalid, or any target path component or destination is a symlink, directory, or escapes canonical `--root` | None |
| `ERR_QUARANTINE_DRIFT` | Multi-file CAS precondition failed: any live target file is missing or its SHA3-512 != recorded `before_sha3_512` | None |
| `ERR_PROMOTE_FAILED` | Staging or atomic rename fault; all already-promoted entries are rolled back and `.stage`/`.bak` files removed (`0` orphans) | Rolled back |
| `ERR_EVIDENCE_PERSIST_FAILED` | Child receipt sealing or CanonFS read-back verification failed; all promoted entries are rolled back (`0` orphans) | Rolled back |

## Atomicity & Zero-Orphan Guarantees

- **`approve` (`0 → +1`):** Stages every entry in the manifest, backs up live
  bytes, atomically promotes all targets, removes all temporary `.t81-resolve.stage`
  and `.t81-resolve.bak` files (`0` orphans), re-verifies post-commit SHA3-512
  digests, and seals the signed child receipt in CanonFS. Any fault rolls back
  every promoted file to its exact pre-approval bytes.
- **`reject` (`0 → -1`):** Touches zero workspace files and seals a signed
  `-1` child receipt permanently closing the quarantine ref.

## Inspector Correlation & Conflict Detection

In `t81 receipt inspect` (`t81.receipt-inspect.v1`), each object in
`quarantines[]` includes:

- `resolution_state`: `"pending"` (`0` resolution receipts), `"approved"` (`1`
  verified `+1` receipt), `"rejected"` (`1` verified `-1` receipt), or
  `"conflict"` (`> 1` resolution receipts or invalid signature — increments
  `tamper_errors` fail-closed).
- `resolution_receipt_ref`: 64-hex CanonFS ref of the child resolution receipt
  (empty string when `"pending"`).

## Formal Model

The state machine and its safety invariants (`SingleResolutionInvariant`,
`NoApproveOnDriftInvariant`, `DistinctApproverInvariant`,
`ZeroOrphanStagingInvariant`) are formally modeled in
`spec/formal/TernaryOSQuarantineResolution.tla`.
