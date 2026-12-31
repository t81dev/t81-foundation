# Experimental Tiers and Hanoi Concepts Layer

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Experimental Tiers and Hanoi Concepts Layer](#experimental-tiers-and-hanoi-concepts-layer)
  - [Purpose and Responsibilities](#purpose-and-responsibilities)
  - [Principal Data Structures and Interfaces](#principal-data-structures-and-interfaces)
  - [Structural View](#structural-view)
  - [Key Invariants / Guarantees](#key-invariants--guarantees)
  - [Principal Failure Modes and Handling](#principal-failure-modes-and-handling)
  - [Indeterminate](#indeterminate)
  - [Evidence](#evidence)

<!-- T81-TOC:END -->


Status: Active  
Last Verified (UTC): 2026-12-30  
Maturity: `Experimental` / `Stubbed`

> **Architecture File Style Guide**
> - Terminology mapping: "Cognitive tiers" -> `research/experimental/tiers/` + `include/t81/experimental/cog/`; "Hanoi concepts" -> `research/experimental/hanoi/`.
> - Link style: repo-relative markdown links to concrete files only.
> - Diagram conventions: GitHub-renderable Mermaid only.
> - Maturity labels: `Frozen`, `Stable`, `Experimental`, `Stubbed`.

## Purpose and Responsibilities

Provide non-DCP experimentation surfaces for cognitive-tier behavior, historical Hanoi kernel concept implementations, and the governed scriptable TernaryOS CLI (`t81 ternaryos`, `#997`) without changing frozen core contracts. Guest tensor/float/fraction support and signed TernaryOS receipts remain deferred.

## Principal Data Structures and Interfaces

- Tier identifiers/status  
  [`include/t81/experimental/cog/tier.hpp`](../../../include/t81/experimental/cog/tier.hpp)
- Tier implementation modules  
  [`research/experimental/tiers/`](../../../research/experimental/tiers)
- Hanoi experimental modules  
  [`research/experimental/hanoi/`](../../../research/experimental/hanoi), [`include/t81/experimental/hanoi/`](../../../include/t81/experimental/hanoi)

## Structural View

```mermaid
flowchart TD
    T[Tier0..Tier5 status/model + VM-internal Tier6] --> VM[VM tier checks/integration paths]
    COG[research/experimental/tiers/cog/*] --> VM
    HAN[research/experimental/hanoi/*] -. historical/experimental .-> VM
    AX[Axion policy engine] --> VM
```
Diagram source: [`../diagrams/experimental-tiers-structure.mmd`](../diagrams/experimental-tiers-structure.mmd)

## Key Invariants / Guarantees

1. These surfaces are not part of DCP by default.
2. Core/frozen semantics must remain unaffected by experimental-tier evolution (as merged via #925 at `fc1c8800b`, `Tier5 -> Tier6` runtime promotion in `runtime/vm/vm_support.cpp` raises only the VM-internal tensor shape ceiling to `72,171` without modifying `include/t81/experimental/cog/tier.hpp` or frozen `include/` headers).
3. Promotions/enforcement interactions occur through explicit VM/Axion integration points.
4. Historical Hanoi spec/docs are archived/non-normative for current core behavior.

## Principal Failure Modes and Handling

| Failure mode | Trigger surface | Handling |
| :--- | :--- | :--- |
| Tier policy violation | tier limit exceeded / unauthorized promotion | deterministic `TierFault` / policy deny in VM |
| Experimental semantic drift | partial/stub implementation differences | bounded as non-DCP; requires governance promotion before stronger claims |
| Overclaim risk | treating experimental as production guarantee | bounded by DCP + determinism registry policy docs |

## Indeterminate

- This doc does not claim full functional completeness of tier/hanoi behavior.
- It does not assert production readiness for these experimental modules.

## Evidence

- [`research/experimental/tiers/README.md`](../../../research/experimental/tiers/README.md)
- [`research/experimental/hanoi/README.md`](../../../research/experimental/hanoi/README.md)
- [`include/t81/experimental/cog/tier.hpp`](../../../include/t81/experimental/cog/tier.hpp)
- [`runtime/vm/vm.cpp`](../../../runtime/vm/vm.cpp)
- [`runtime/vm/vm_support.cpp`](../../../runtime/vm/vm_support.cpp)
- [`spec/cognitive-tiers.md`](../../../spec/cognitive-tiers.md)
- [`spec/supplemental/hanoi-kernel-spec.md`](../../../spec/supplemental/hanoi-kernel-spec.md)
- [`docs/process/product/DETERMINISTIC_CORE_PROFILE.md`](../../process/product/DETERMINISTIC_CORE_PROFILE.md)
