#include <algorithm>
#include <cstdint>
#include <limits>
#include <memory>

#include "t81/axion/reasons.hpp"
#include "t81/isa/encoding.hpp"
#include "t81/vm/vm.hpp"
#include "test_runtime_check.hpp"

namespace {

using t81::axion::VerdictKind;
using t81::tisc::Insn;
using t81::tisc::Opcode;
using t81::vm::Trap;
using t81::vm::ValueTag;

constexpr Insn kQuantize{Opcode::QUANT_TERN, 2, 1, 0};

class DenyQuantization final : public t81::axion::Engine {
public:
  t81::axion::Verdict evaluate(const t81::axion::SyscallContext& context) override {
    if (context.syscall == t81::axion::reasons::kStep &&
        context.next_opcode == Opcode::QUANT_TERN) {
      T81_TEST_CHECK(context.pc == 0);
      return {VerdictKind::Deny, "quantization denied"};
    }
    return {VerdictKind::Allow, "allowed"};
  }
};

void expect_unchanged_destination(const t81::vm::IVirtualMachine& vm) {
  const auto& context = vm.state().contexts.front();
  T81_TEST_CHECK(context.registers[2] == 1);
  T81_TEST_CHECK(context.register_tags[2] == ValueTag::Bool);
}

}  // namespace

int main() {
  auto vm = t81::vm::make_interpreter_vm();
  t81::tisc::Program program;
  program.insns = {kQuantize, {Opcode::Halt}};
  const auto decoded = t81::tisc::decode(t81::tisc::encode(program));
  T81_TEST_CHECK(decoded);

  vm->load_program(*decoded);
  vm->set_register(1, -101, ValueTag::Int);
  vm->set_register(2, 1, ValueTag::Bool);
  if (!T81_QUANT_TERN_ENABLED) {
    const auto result = vm->step();
    T81_TEST_CHECK(!result && result.error() == Trap::DecodeFault);
    expect_unchanged_destination(*vm);
    return 0;
  }

  struct QuantizationCase {
    std::int64_t input;
    std::int64_t output;
  };
  constexpr QuantizationCase cases[] = {
      {std::numeric_limits<std::int64_t>::min(), -1},
      {-101, -1},
      {-100, 0},
      {0, 0},
      {100, 0},
      {101, 1},
      {std::numeric_limits<std::int64_t>::max(), 1},
  };
  for (const auto& [input, output] : cases) {
    vm->load_program(*decoded);
    vm->set_register(1, input, ValueTag::Int);
    vm->set_register(2, 1, ValueTag::Bool);
    T81_TEST_CHECK(vm->run_to_halt(2));
    const auto& context = vm->state().contexts.front();
    T81_TEST_CHECK(context.registers[2] == output);
    T81_TEST_CHECK(context.register_tags[2] == ValueTag::Int);
  }

  for (const Insn invalid : {Insn{Opcode::QUANT_TERN, 243, 1}, Insn{Opcode::QUANT_TERN, 2, -1},
                             Insn{Opcode::QUANT_TERN, 2, 1, 1}, Insn{Opcode::NEURAL_FWD, 2, 1}}) {
    program.insns.front() = invalid;
    vm->load_program(program);
    vm->set_register(2, 1, ValueTag::Bool);
    const auto result = vm->step();
    T81_TEST_CHECK(!result && result.error() == Trap::DecodeFault);
    expect_unchanged_destination(*vm);
  }

  vm->load_program(*decoded);
  vm->set_register(1, 1, ValueTag::Bool);
  vm->set_register(2, 1, ValueTag::Bool);
  const auto type_error = vm->step();
  T81_TEST_CHECK(!type_error && type_error.error() == Trap::TypeFault);
  expect_unchanged_destination(*vm);

  program.insns.front() = {Opcode::QUANT_TERN, 0, 1};
  vm->load_program(program);
  vm->set_register(1, -101, ValueTag::Int);
  T81_TEST_CHECK(vm->step());
  T81_TEST_CHECK(vm->state().contexts.front().registers[0] == 0);

  auto denied_vm = t81::vm::make_interpreter_vm(std::make_unique<DenyQuantization>());
  denied_vm->load_program(*decoded);
  denied_vm->set_register(1, -101, ValueTag::Int);
  denied_vm->set_register(2, 1, ValueTag::Bool);
  const auto denied = denied_vm->step();
  T81_TEST_CHECK(!denied && denied.error() == Trap::SecurityFault);
  expect_unchanged_destination(*denied_vm);
  const auto& log = denied_vm->state().axion_log;
  T81_TEST_CHECK(std::any_of(log.begin(), log.end(), [](const auto& event) {
    return event.opcode == Opcode::QUANT_TERN && event.verdict.kind == VerdictKind::Deny &&
           event.verdict.reason == "quantization denied";
  }));
}
