# T81Lang Layer

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81Lang Layer](#t81lang-layer)
  - [Purpose and Responsibilities](#purpose-and-responsibilities)
  - [Principal Data Structures and Interfaces](#principal-data-structures-and-interfaces)
  - [Compilation Flow](#compilation-flow)
  - [Key Invariants / Guarantees](#key-invariants--guarantees)
  - [Opt-In Frontends and Backends](#opt-in-frontends-and-backends)
  - [Principal Failure Modes and Handling](#principal-failure-modes-and-handling)
  - [Indeterminate](#indeterminate)
  - [Evidence](#evidence)
  - [Acceptance Criteria](#acceptance-criteria)

<!-- T81-TOC:END -->


Status: Active  
Last Verified (UTC): 2026-12-29  
Maturity: `Stable` (governed non-DCP), `Experimental` for the opt-in foreign frontends and backends

> **Architecture File Style Guide**
> - Terminology mapping: "Frontend" -> `runtime/lang/frontend/`; "Standard library" -> `runtime/lang/stdlib/`; "IR" -> `include/t81/ir/`.
> - Link style: repo-relative markdown links to concrete files only.
> - Diagram conventions: GitHub-renderable Mermaid only.
> - Maturity labels: `Frozen`, `Stable`, `Experimental`, `Stubbed`.

## Purpose and Responsibilities

Compile T81Lang source into TISC programs. The language specification is `spec/t81lang-spec.md` (version 1.9.0).

## Principal Data Structures and Interfaces

- Lexer, parser, and AST  
  [`runtime/lang/frontend/lexer.cpp`](../../../runtime/lang/frontend/lexer.cpp), [`runtime/lang/frontend/parser.cpp`](../../../runtime/lang/frontend/parser.cpp), [`include/t81/frontend/ast.hpp`](../../../include/t81/frontend/ast.hpp)
- Semantic analysis and builtins  
  [`runtime/lang/frontend/semantic_analyzer.cpp`](../../../runtime/lang/frontend/semantic_analyzer.cpp), [`runtime/lang/frontend/builtin_registry.cpp`](../../../runtime/lang/frontend/builtin_registry.cpp)
- IR generation and TISC emission  
  [`runtime/lang/frontend/ir_generator.cpp`](../../../runtime/lang/frontend/ir_generator.cpp), [`runtime/isa/binary_emitter.cpp`](../../../runtime/isa/binary_emitter.cpp)
- Driver entry point `build_program_from_source`  
  [`include/t81/cli/driver.hpp`](../../../include/t81/cli/driver.hpp), [`cli/cli/core/driver.cpp`](../../../cli/cli/core/driver.cpp)
- Standard library sources  
  [`runtime/lang/stdlib/std/`](../../../runtime/lang/stdlib/std)

## Compilation Flow

```mermaid
flowchart LR
    SRC[T81Lang source] --> LEX[Lexer]
    LEX --> PAR[Parser]
    PAR --> AST[AST]
    AST --> SEM[Semantic analyzer]
    SEM --> IR[IR generator]
    IR --> EMIT[TISC binary emitter]
    EMIT --> PROG[TISC Program]
```
Diagram source: [`../diagrams/t81lang-pipeline.mmd`](../diagrams/t81lang-pipeline.mmd)

## Key Invariants / Guarantees

1. Compilation output for the determinism fixtures is checked by the T81Lang reproducibility gate.
2. The compiler does not insert narrowing conversions implicitly.
3. `t81 code` is the primary CLI workflow for checking, building, and running T81Lang.

## Opt-In Frontends and Backends

`runtime/lang/` also holds the C, Rust, and Python frontends and the LLVM and MLIR backends. Each is off by default and requires its `T81_ENABLE_*` CMake option.

## Principal Failure Modes and Handling

| Failure mode | Trigger surface | Handling |
| :--- | :--- | :--- |
| Syntax or semantic error | parser or semantic analyzer | compilation fails and no program is produced |
| Reproducibility drift | fixture output hash changes | `t81lang_repro_gate.py` fails in CI |

## Indeterminate

- This document does not claim complete coverage of every specified language feature.

## Evidence

- [`spec/t81lang-spec.md`](../../../spec/t81lang-spec.md)
- [`runtime/lang/frontend/parser.cpp`](../../../runtime/lang/frontend/parser.cpp)
- [`runtime/lang/frontend/semantic_analyzer.cpp`](../../../runtime/lang/frontend/semantic_analyzer.cpp)
- [`runtime/lang/frontend/ir_generator.cpp`](../../../runtime/lang/frontend/ir_generator.cpp)
- [`include/t81/cli/driver.hpp`](../../../include/t81/cli/driver.hpp)
- [`cli/cli/core/driver.cpp`](../../../cli/cli/core/driver.cpp)
- [`cmake/Options.cmake`](../../../cmake/Options.cmake)
- [`scripts/ci/t81lang_repro_gate.py`](../../../scripts/ci/t81lang_repro_gate.py)
- [`tests/cpp/t81lang_conformance_baseline_test.cpp`](../../../tests/cpp/t81lang_conformance_baseline_test.cpp)

## Acceptance Criteria

- Every behavioral claim maps to at least one item in **Evidence**.
- Opt-in frontends and backends are identified as experimental.
