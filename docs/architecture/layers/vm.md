# VM Layer (T81VM Interpreter)

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [VM Layer (T81VM Interpreter)](#vm-layer-t81vm-interpreter)
  - [Purpose and Responsibilities](#purpose-and-responsibilities)
  - [Maturity](#maturity)
  - [Principal Data Structures and Interfaces](#principal-data-structures-and-interfaces)
  - [Internal Structure (Interpreter)](#internal-structure-interpreter)
  - [Dispatch / Enforcement Flow](#dispatch--enforcement-flow)
  - [Key Invariants / Guarantees](#key-invariants--guarantees)
  - [Principal Failure Modes and Handling](#principal-failure-modes-and-handling)
  - [Determinism Boundary Notes](#determinism-boundary-notes)
  - [Indeterminate](#indeterminate)
  - [Evidence](#evidence)
  - [Acceptance Criteria](#acceptance-criteria)

<!-- T81-TOC:END -->


Status: Active  
Last Verified (UTC): 2026-12-30  
Maturity: `Stable` interpreter, `Experimental` trace/JIT path

> **Architecture File Style Guide**
> - **Terminology mapping:** "Interpreter" -> `runtime/vm/vm.cpp` (`Interpreter` class); "VM state" -> `include/t81/vm/state.hpp`; "Trap" -> `include/t81/vm/traps.hpp`; "Axion check" -> `eval_axion_call(...)` in `runtime/vm/vm.cpp`.
> - **Code/spec links:** use direct file links; avoid inferred behavior not present in code/spec.
> - **Diagram conventions:** Mermaid only; decision diamonds are policy/trap points.
> - **Maturity labels:** `Frozen`, `Stable`, `Experimental`, `Stubbed`.

## Purpose and Responsibilities

Execute `TISC v1.9.0` instructions deterministically through the reference interpreter path, maintain machine state, and enforce policy checks before privileged or sensitive effects.

Primary interface: [`include/t81/vm/vm.hpp`](../../../include/t81/vm/vm.hpp) (`IVirtualMachine`, `make_interpreter_vm`).

## Maturity

`Stable` for interpreter execution path in bounded deterministic profile.  
`Experimental` for trace/JIT acceleration path pending full equivalence status.

## Principal Data Structures and Interfaces

- `State` and `ThreadContext`: registers, memory segments, handles, trace and Axion event logs  
  [`include/t81/vm/state.hpp`](../../../include/t81/vm/state.hpp)
- Trap taxonomy (`DecodeFault`, `BoundsFault`, `SecurityFault`, etc.)  
  [`include/t81/vm/traps.hpp`](../../../include/t81/vm/traps.hpp)
- Interpreter implementation and dispatch switch (`step()` + `#include "internal/*.inc"`)  
  [`runtime/vm/vm.cpp`](../../../runtime/vm/vm.cpp), [`runtime/vm/vm_support.cpp`](../../../runtime/vm/vm_support.cpp)
- Internal helper modules for memory/GC/policy-bridge/tensor/value operations and AI opcode arms (`vm_ai_opcodes.inc`, `tensor_helpers.cpp`, `dualrail_avx512.cpp`)  
  [`runtime/vm/internal/`](../../../runtime/vm/internal), [`runtime/vm/tensor_helpers.cpp`](../../../runtime/vm/tensor_helpers.cpp), [`runtime/vm/dualrail_avx512.cpp`](../../../runtime/vm/dualrail_avx512.cpp)
- Trace JIT compiler (`Experimental` / non-DCP)  
  [`runtime/vm/jit/jit_compiler.cpp`](../../../runtime/vm/jit/jit_compiler.cpp)

## Internal Structure (Interpreter)

```mermaid
flowchart TD
    VM["Interpreter"]
    LOAD["load_program()"]
    STEP["step()"]
    RUN["run_to_halt()"]
    STATE["State / ThreadContext"]
    AX["Axion Governance Engine"]
    JIT["JitCompiler / compiled traces"]
    HELP["Internal helpers"]

    VM --> LOAD
    VM --> STEP
    VM --> RUN

    LOAD --> STATE
    STEP --> STATE
    STEP --> AX
    STEP --> JIT
    STEP --> HELP
```
Diagram source: [`../diagrams/vm-internal-structure.mmd`](../diagrams/vm-internal-structure.mmd)

## Dispatch / Enforcement Flow

```mermaid
flowchart TD
    STEP["step()"] --> HALTQ{"Halted or no runnable context?"}
    HALTQ -- "yes" --> RET["return"]
    HALTQ -- "no" --> INJ["Deterministic fault injection check"]

    INJ --> TRACEQ{"Compiled trace at PC?"}

    TRACEQ -- "yes" --> TENTER["Axion check: trace enter"]
    TENTER --> TEXE["Execute trace (per-instruction policy callback)"]
    TEXE --> TEXIT["Axion check: trace exit / deopt"]
    TEXIT --> DEOPTQ{"Deopt?"}
    DEOPTQ -- "yes" --> INVALID["Invalidate trace; continue interpreter"]
    DEOPTQ -- "no" --> RET

    TRACEQ -- "no" --> FETCH["Fetch instruction; increment counters"]
    INVALID --> FETCH

    FETCH --> HOT["Hotspot accounting; optional trace compile"]
    HOT --> ASTEP["Axion step check"]
    ASTEP --> DENYQ{"Verdict deny?"}
    DENYQ -- "yes" --> DENY["Record event; raise SecurityFault"]
    DENYQ -- "no" --> DISPATCH["switch(opcode)"]

    DISPATCH --> TRAPQ{"Trap?"}
    TRAPQ -- "yes" --> TRAP["Log trace/event; return trap"]
    TRAPQ -- "no" --> ROT["Sync system registers; rotate context"]
    ROT --> RET
```
Diagram source: [`../diagrams/vm-dispatch-flow.mmd`](../diagrams/vm-dispatch-flow.mmd)

## Key Invariants / Guarantees

1. Axion policy is evaluated before instruction effects (`kStep`) and around JIT trace transitions (`kJitTraceEnter`, `kJitTraceExit`, `kJitTraceDeopt`).
2. Out-of-bounds memory paths are converted to deterministic bounds faults with recorded reason strings (through `log_bounds_fault` helpers).
3. Trap results are explicit `std::expected<void, Trap>` results from `step()` and `run_to_halt()`.
4. Context scheduling is deterministic round-robin over active contexts.
5. GC runs on a deterministic interval counter (`kGcInterval`) with explicit Axion event logging.

## Principal Failure Modes and Handling

| Failure mode | Trigger surface | Handling path |
| :--- | :--- | :--- |
| `DecodeFault` | invalid register/handle/decode preconditions | trap from opcode branch in `step()` |
| `BoundsFault` | invalid stack/heap/tensor/meta access | `log_bounds_fault(...)` + trap |
| `TypeFault` | mismatched `ValueTag`/operand expectations | trap in opcode handling |
| `SecurityFault` | Axion deny verdict or blocked privileged opcodes | Axion event + trap |
| `TierFault` | cognitive-tier constraint violations | deterministic deny reason + trap |

## Determinism Boundary Notes

- Interpreter path is in DCP scope (see profile/registry docs).
- JIT components exist in the runtime (`runtime/vm/jit/jit_compiler.cpp`, including `Int` register-tag deopt guards on comparison opcodes added on `cursor/self-hosting-ternary-ai`, merged via #925 at `fc1c8800b`) and must be treated as `Experimental` / non-DCP until equivalence status is explicitly upgraded.
- Merged via #925 (`fc1c8800b`), `Tier5 -> Tier6` promotion (`72,171` shape ceiling in `runtime/vm/vm_support.cpp`) and non-canonical host-float transformer fast paths (`runtime/vm/internal/vm_ai_opcodes.inc`, `runtime/vm/tensor_helpers.cpp`) co-exist with `canonical_fixed_authoritative()`; only the canonical scalar path carries DCP equivalence authority.
- Floating-point transcendentals/division remain bounded-exception surfaces per VM spec.
- `TNew` tensor allocation is capped by `kMaxTNewElements` (#953).

## Indeterminate

- End-to-end formal proof of interpreter/JIT equivalence is not asserted here.
- This document does not classify every opcode as DCP/non-DCP; it describes VM-layer behavior only.

## Evidence

- [`runtime/vm/vm.cpp`](../../../runtime/vm/vm.cpp)
- [`runtime/vm/vm_support.cpp`](../../../runtime/vm/vm_support.cpp)
- [`runtime/vm/internal/vm_ai_opcodes.inc`](../../../runtime/vm/internal/vm_ai_opcodes.inc)
- [`runtime/vm/tensor_helpers.cpp`](../../../runtime/vm/tensor_helpers.cpp)
- [`runtime/vm/jit/jit_compiler.cpp`](../../../runtime/vm/jit/jit_compiler.cpp)
- [`include/t81/vm/vm.hpp`](../../../include/t81/vm/vm.hpp)
- [`include/t81/vm/state.hpp`](../../../include/t81/vm/state.hpp)
- [`include/t81/vm/traps.hpp`](../../../include/t81/vm/traps.hpp)
- [`spec/t81vm-spec.md`](../../../spec/t81vm-spec.md)
- [`docs/process/product/DETERMINISTIC_CORE_PROFILE.md`](../../process/product/DETERMINISTIC_CORE_PROFILE.md)
- [`docs/governance/DETERMINISM_SURFACE_REGISTRY.md`](../../governance/DETERMINISM_SURFACE_REGISTRY.md)

## Acceptance Criteria

- Every behavioral claim maps to at least one item in **Evidence**.
- Trap and policy enforcement paths are documented explicitly.
- Determinism claims are bounded and do not exceed DCP scope.
- All diagrams render in GitHub Markdown.
