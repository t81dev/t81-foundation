#!/usr/bin/env bash
# Check the checked-in opcode definitions. Integration prototypes are opt-in.
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
case "${1:-}" in
  csi)
    lane="CSI"
    define=T81_PROBE_CSI
    prototype="$script_dir/../experimental/ai/csi/csi_integration.cpp"
    ;;
  advanced_ai)
    lane="Advanced AI"
    define=T81_PROBE_ADVANCED_AI
    prototype="$script_dir/advanced_ai_integration.cpp"
    ;;
  *)
    echo "usage: $0 {csi|advanced_ai} [--integration]" >&2
    exit 2
    ;;
esac
shift
if [[ $# -gt 1 || ( $# -eq 1 && $1 != --integration ) ]]; then
  echo "usage: $0 {csi|advanced_ai} [--integration]" >&2
  exit 2
fi
compiler="${CXX:-c++}"
include_dir="$script_dir/../include"

if [[ $# -eq 1 ]]; then
  echo "Compiling the $lane integration prototype"
  exec "$compiler" -std=c++23 -I"$include_dir" -fsyntax-only "$prototype"
fi

work_dir="$(mktemp -d "${TMPDIR:-/tmp}/t81-opcode-probe.XXXXXX")"
trap 'rm -rf "$work_dir"' EXIT
"$compiler" -std=c++23 -I"$include_dir" -D"$define" -x c++ - -o "$work_dir/probe" <<'CPP'
#include <iostream>
#include <string_view>

#include "t81/isa/opcodes.hpp"
#if defined(T81_PROBE_ADVANCED_AI)
#include "t81/isa/advanced_ai_opcodes.hpp"
#endif

int main() {
  using t81::tisc::Opcode;
#if defined(T81_PROBE_CSI)
  constexpr auto first = static_cast<unsigned>(Opcode::STOCHASTIC_DECODE);
  constexpr auto last = static_cast<unsigned>(Opcode::POLICY_RECORD_DECISION);
  static_assert(first == 0xD0 && last == 0xDB);
#else
  constexpr auto first = static_cast<unsigned>(Opcode::NEURAL_FWD);
  constexpr auto last = static_cast<unsigned>(Opcode::QUANT_MIXED);
  static_assert(first == 0xE0 && last == 0xEF);
#endif
  for (auto value = first; value <= last; ++value) {
    const auto opcode = static_cast<Opcode>(value);
    if (t81::tisc::opcode_name(opcode) == "Unknown") {
      std::cerr << "Missing opcode name for " << value << '\n';
      return 1;
    }
#if defined(T81_PROBE_ADVANCED_AI)
    using t81::isa::AdvancedAIOpcode;
    if (t81::isa::to_tisc_opcode(static_cast<AdvancedAIOpcode>(value)) != opcode) {
      std::cerr << "Advanced AI opcode conversion mismatch for " << value << '\n';
      return 1;
    }
#endif
  }
  std::cout << "Checked " << (last - first + 1) << " opcode definitions.\n";
}
CPP
"$work_dir/probe"
