# `vm/`

Implementation of the T81VM runtime.

## Scope
- Instruction execution loop
- VM state transitions and trap handling
- Runtime loading/dispatch plumbing

## Key Files
- `vm.cpp`: interpreter dispatch integration and opcode-family orchestration.
- `tensor_helpers.cpp`: tensor decode/load/compute and checked trap helpers.
- `policy_trace_bridge.cpp`: Axion syscall context/reason/event bridge helpers.
- `runtime_state_helpers.cpp`: deterministic system-register/signature synchronization.
- `gc_helpers.cpp`: GC mark/sweep and heap compaction helpers.

## Related Interfaces
- `include/t81/vm/vm.hpp`
- `include/t81/vm/state.hpp`
- `include/t81/vm/traps.hpp`

## Notes
- VM behavior must remain deterministic for identical program + inputs.
- Floating-point division (`FDIV`) uses IEEE 754 correctly-rounded division (bit-exact on conformant platforms). Transcendental opcodes (`FSIN`, `FCOS`, `FEXP`, etc.) route through `t81_soft_math` (RFC-0030) — no host libm dependency.
- Any opcode semantic change should be mirrored in tests under `tests/cpp`.

## Experimental opcode checks

From the repository root, use a compiler with C++23 support.

```sh
bash vm/run_csi_syntax_tests.sh
bash vm/run_advanced_ai_tests.sh
```

These probes compile the checked-in ISA headers and verify the assigned opcode
ranges and names. The advanced AI probe also checks conversion to TISC opcodes.
Each script accepts `--integration` to compile its prototype and show compiler
diagnostics. CSI needs decoder and provenance headers absent from this checkout.
The advanced AI prototype still uses obsolete VM, policy, and storage types.

### Opt-in scalar QUANT_TERN

The root build option `T81_ENABLE_EXPERIMENTAL_QUANT_TERN=ON` enables
`QUANT_TERN` (`0xE8`) in the interpreter. It uses two register operands
in a TISC `Insn` (`a` for the destination and `b` for the source).
The reserved third operand `c` must be zero.

The source is a signed integer in thousandths. Inputs below `-100` produce
`-1`, inputs above `100` produce `1`, and the inclusive interval
`[-100, 100]` produces `0`. The result has the integer tag. Invalid
registers and a nonzero reserved operand cause `DecodeFault`. A source with
another tag causes `TypeFault`. The interpreter's Axion step check sees
the opcode before the destination can change. A Deny verdict causes
`SecurityFault`. The interpreter applies its usual protected-register
write rules. It uses the configured VM engine, which defaults to an
allow-all engine when no policy engine is supplied.

This opcode is disabled by default. The opt-in contract covers the scalar
interpreter path and leaves the other advanced AI prototype opcodes disabled.

```sh
cmake -S . -B build/quant-tern -DT81_ENABLE_EXPERIMENTAL_QUANT_TERN=ON
cmake --build build/quant-tern --target t81_vm_quant_tern_test
ctest --test-dir build/quant-tern --no-tests=error --output-on-failure -R '^t81_vm_quant_tern_test$'
```

### Integration follow-through

1. Keep the two `QUANT_TERN` configurations in the AI Experiments CI lane.
   The default test expects `DecodeFault`. The separate opt-in build tests
   the threshold, typed operands, and an Axion denial before the write.
2. The [standalone CSI sample](../experimental/ai/csi/README.md#standalone-seeded-sample)
   has an explicit integer draw mapping, Axion authorization, and a CanonFS
   record. Its opt-in tests exercise known draws, policy denial and replay.
3. Define a VM operand and result contract for a single sampling opcode
   before connecting the standalone path to dispatch. Keep the broader
   decoder and sampler prototypes separate while their API port is open.

The CSI prototype's historical `RFC-00E1` label collides with the repository's
[draft arithmetic evaluation contract](../spec/rfcs/RFC-00E1-balanced-ternary-multi-precision-arithmetic-contract.md).
Use the prototype name for CSI engineering work. The
[decoder](../experimental/ai/csi/stochastic_decoder.cpp) currently uses
`std::discrete_distribution`. The
[provenance prototype](../experimental/ai/csi/stochastic_provenance.cpp)
includes elapsed time in the serialized data that feeds the chain hash.
The standalone sample uses integer draws and an evidence record without timing.
