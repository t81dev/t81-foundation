# CanonFS Layer

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [CanonFS Layer](#canonfs-layer)
  - [Purpose and Responsibilities](#purpose-and-responsibilities)
  - [Principal Data Structures and Interfaces](#principal-data-structures-and-interfaces)
  - [Data Flow](#data-flow)
  - [Key Invariants / Guarantees](#key-invariants--guarantees)
  - [Principal Failure Modes and Handling](#principal-failure-modes-and-handling)
  - [Indeterminate](#indeterminate)
  - [Evidence](#evidence)

<!-- T81-TOC:END -->


Status: Active  
Last Verified (UTC): 2026-12-29  
Maturity: `Stable` (bounded persistence/integrity surface)

> **Architecture File Style Guide**
> - Terminology mapping: "CanonFS Driver" -> `runtime/fs/*`; "Canon types" -> `include/t81/canonfs/canon_types.hpp`; "Axion hook" -> `include/t81/canonfs/axion_hook.hpp`.
> - Link style: repo-relative markdown links to concrete files only.
> - Diagram conventions: GitHub-renderable Mermaid only.
> - Maturity labels: `Frozen`, `Stable`, `Experimental`, `Stubbed`.

## Purpose and Responsibilities

Provide content-addressed object storage with deterministic write/read behavior, capability publication/revocation, parity repair APIs, and optional Axion verdict hooks around filesystem operations. CanonFS also stores receipt ledgers, quarantined agent changes, and `SBDR1T2D` weight artifacts, and it exchanges objects with host filesystems through the accepted `RFC-00D1` v1 JSON interchange contract.

## Principal Data Structures and Interfaces

- `Driver` abstract interface (`write/read/publish/revoke/repair`)  
  [`include/t81/canonfs/canon_driver.hpp`](../../../include/t81/canonfs/canon_driver.hpp)
- Canon object and reference types (`CanonRef`, `ObjectType`, capability structs)  
  [`include/t81/canonfs/canon_types.hpp`](../../../include/t81/canonfs/canon_types.hpp)
- Axion policy hook helpers  
  [`include/t81/canonfs/axion_hook.hpp`](../../../include/t81/canonfs/axion_hook.hpp), [`runtime/kernel/axion/canonfs_hook.cpp`](../../../runtime/kernel/axion/canonfs_hook.cpp)
- Drivers: in-memory and persistent  
  [`runtime/fs/in_memory_driver.cpp`](../../../runtime/fs/in_memory_driver.cpp), [`runtime/fs/persistent_driver.cpp`](../../../runtime/fs/persistent_driver.cpp)
- RFC-00D1 interchange (`t81 canonfs import` / `t81 canonfs export`)  
  [`runtime/fs/canonfs_interchange.cpp`](../../../runtime/fs/canonfs_interchange.cpp), [`runtime/fs/canonfs_interchange_ops.cpp`](../../../runtime/fs/canonfs_interchange_ops.cpp)

## Data Flow

```mermaid
flowchart TD
    W[write_object] --> H[hash/canonical ref]
    H --> AX{Axion hook}
    AX -- allow --> P[persist object/capability state]
    AX -- deny --> E[CapabilityError / rejected op]

    R[read_object_bytes] --> L[load bytes]
    L --> V{read verify enabled?}
    V -- yes --> RH[re-hash and compare CanonRef]
    RH -- mismatch --> D[DecodeError]
    RH -- match --> OUT[return bytes]
    V -- no --> OUT
```
Diagram source: [`../diagrams/canonfs-dataflow.mmd`](../diagrams/canonfs-dataflow.mmd)

## Key Invariants / Guarantees

1. Object identity is content-addressed by canonical hash reference (`SHA3-512` / `CanonHash81`), with `#914` binding `provenance.source_sha3_512` on imported model artifacts through `classify-fixed` / `RFC-00D4` receipt handoffs and lexical symlink rejection before materialization.
2. Read-path verification is enabled by default (diagnostic override via environment switch); `SBDR1T2D` (`K* = 0`) weight artifacts verify block headers and dual-rail integrity prior to `WLOAD` / `WeightsLoad` execution.
3. Driver APIs return explicit deterministic error enums (`Error`), not implicit failure states; `cli/cli/core/driver.cpp` conditionally opens `.t81_canonfs` only when `T81_CANONFS_ROOT` is set or CanonFS/Axion opcodes appear.
4. Axion hook evaluation can gate mutation/read operations when configured; content identity verifies byte integrity, not external provenance truth.
5. The `RFC-00D1` v1 JSON interchange contract was accepted on 2026-12-06. Archive/bundle export, symlink interchange, and live-sync are out of scope for v1.

## Principal Failure Modes and Handling

| Failure mode | Trigger surface | Handling |
| :--- | :--- | :--- |
| `NotFound` | missing object/capability | explicit `Result<..., Error>` failure |
| `CapabilityError` | denied capability or hook decision | operation rejected deterministically |
| `DecodeError` | read-hash mismatch or decode failure | deterministic read failure |
| `ParityFailure` | repair path cannot restore expected data | explicit repair failure |
| `InvalidObject` | malformed object metadata/type | deterministic API error |

## Indeterminate

- This document does not assert full formal verification of all parity-repair recovery paths.
- It does not classify every CanonFS extension object type as DCP/non-DCP.

## Evidence

- [`include/t81/canonfs/canon_driver.hpp`](../../../include/t81/canonfs/canon_driver.hpp)
- [`include/t81/canonfs/canon_types.hpp`](../../../include/t81/canonfs/canon_types.hpp)
- [`include/t81/canonfs/axion_hook.hpp`](../../../include/t81/canonfs/axion_hook.hpp)
- [`runtime/fs/in_memory_driver.cpp`](../../../runtime/fs/in_memory_driver.cpp)
- [`runtime/fs/persistent_driver.cpp`](../../../runtime/fs/persistent_driver.cpp)
- [`runtime/fs/canonfs_interchange_ops.cpp`](../../../runtime/fs/canonfs_interchange_ops.cpp)
- [`cli/cli/core/driver.cpp`](../../../cli/cli/core/driver.cpp)
- [`runtime/kernel/axion/canonfs_hook.cpp`](../../../runtime/kernel/axion/canonfs_hook.cpp)
- [`spec/supplemental/canonfs-spec.md`](../../../spec/supplemental/canonfs-spec.md)
- [`spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md`](../../../spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md)
- [`runtime/fs/canonfs_interchange.cpp`](../../../runtime/fs/canonfs_interchange.cpp)
