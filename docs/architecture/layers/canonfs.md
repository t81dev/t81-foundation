# CanonFS Layer

Status: Active  
Last Updated: 2026-11-20\
Maturity: `Stable` (bounded persistence/integrity surface)

> **Architecture File Style Guide**
> - Terminology mapping: "CanonFS Driver" -> `fs/*`; "Canon types" -> `include/t81/canonfs/canon_types.hpp`; "Axion hook" -> `include/t81/canonfs/axion_hook.hpp`.
> - Link style: repo-relative markdown links to concrete files only.
> - Diagram conventions: GitHub-renderable Mermaid only.
> - Maturity labels: `Frozen`, `Stable`, `Experimental`, `Stubbed`.

## Purpose and Responsibilities

Provide content-addressed object storage with deterministic write/read behavior, capability publication/revocation, parity repair APIs, and optional Axion verdict hooks around filesystem operations.

## Principal Data Structures and Interfaces

- `Driver` abstract interface (`write/read/publish/revoke/repair`)  
  [`include/t81/canonfs/canon_driver.hpp`](../../../include/t81/canonfs/canon_driver.hpp)
- Canon object and reference types (`CanonRef`, `ObjectType`, capability structs)  
  [`include/t81/canonfs/canon_types.hpp`](../../../include/t81/canonfs/canon_types.hpp)
- Axion policy hook helpers  
  [`include/t81/canonfs/axion_hook.hpp`](../../../include/t81/canonfs/axion_hook.hpp), [`kernel/axion/canonfs_hook.cpp`](../../../kernel/axion/canonfs_hook.cpp)
- Drivers: in-memory and persistent  
  [`fs/in_memory_driver.cpp`](../../../fs/in_memory_driver.cpp), [`fs/persistent_driver.cpp`](../../../fs/persistent_driver.cpp)

## Host Interchange

The CLI exposes `canonfs import` and `canonfs export` for host files and
directories. The CLI passes the selected built-in profile and any explicit
policy document into the interchange operations. The operations apply those
constraints and report `ok`, `partial`, or `error` in the v1 JSON result.
Results can reference validated manifest and provenance records. Those
references identify stored content, and the records describe what the operation
reported.

See the [RFC-00D1 candidate contract](../../../spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md#12-current-v1-candidate-contract),
the [CLI handler](../../../tools/cli/core/cmd_axion_canonfs.cpp), and the
[interchange implementation](../../../fs/canonfs_interchange_ops.cpp).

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

1. Object identity is content-addressed by canonical hash reference.
2. Read-path verification is enabled by default (diagnostic override via environment switch).
3. Driver APIs return explicit deterministic error enums (`Error`), not implicit failure states.
4. Axion hook evaluation can gate mutation/read operations when configured.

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
- [`fs/in_memory_driver.cpp`](../../../fs/in_memory_driver.cpp)
- [`fs/persistent_driver.cpp`](../../../fs/persistent_driver.cpp)
- [`kernel/axion/canonfs_hook.cpp`](../../../kernel/axion/canonfs_hook.cpp)
- [`spec/supplemental/canonfs-spec.md`](../../../spec/supplemental/canonfs-spec.md)
