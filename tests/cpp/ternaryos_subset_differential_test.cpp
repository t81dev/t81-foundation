// Compares the TernaryOS guest TISC subset with T81VM on generated programs.

#include "cli/cli/core/ternaryos_core.hpp"
#include "runtime/kernel/axion/shell/tisc_subset.hpp"
#include "t81/isa/opcodes.hpp"

#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>

namespace {

using namespace t81::cli::ternos;
namespace subset = t81::ternaryos::subset;
using t81::tisc::LiteralKind;
using t81::tisc::Opcode;

struct Rng {
  std::uint64_t s;
  std::uint64_t next() {
    s ^= s << 13;
    s ^= s >> 7;
    s ^= s << 17;
    return s;
  }
  int range(int n) { return static_cast<int>(next() % static_cast<std::uint64_t>(n)); }
  bool chance(int percent) { return range(100) < percent; }
};

struct Builder {
  t81::tisc::Program p;
  int at() const { return static_cast<int>(p.insns.size()); }
  void op(Opcode o, int a = 0, std::int64_t b = 0, int c = 0, LiteralKind k = LiteralKind::Int) {
    t81::tisc::Insn in;
    in.opcode = o;
    in.a = a;
    in.b = b;
    in.c = c;
    in.literal_kind = k;
    p.insns.push_back(in);
  }
};

const Opcode kArith[] = {Opcode::Add, Opcode::Sub, Opcode::Mul, Opcode::Div, Opcode::Mod};
const Opcode kCmp[] = {Opcode::Less,         Opcode::LessEqual, Opcode::Greater,
                       Opcode::GreaterEqual, Opcode::Equal,     Opcode::NotEqual};
const Opcode kTrit[] = {Opcode::TAnd, Opcode::TOr, Opcode::TXor};

// Integer registers 1..8 and 81..84, string registers 20..23, ADT registers 30..33.
int ireg(Rng& r) {
  const int i = r.range(12);
  return i < 8 ? 1 + i : 73 + i;
}

t81::tisc::Program generate(std::uint64_t seed, bool allow_faults) {
  Rng r{seed * 0x9E3779B97F4A7C15ull + 1};
  Builder b;
  b.p.symbol_pool = {"", "alpha", "alphabet", "beta", "Zed"};
  for (int i = 0; i < 12; ++i) {
    const int reg = i < 8 ? 1 + i : 73 + i;
    b.op(Opcode::LoadImm, reg, r.range(200) - 100);
  }
  for (int i = 0; i < 4; ++i)
    b.op(Opcode::LoadImm, 20 + i, 1 + r.range(5), 0, LiteralKind::SymbolHandle);
  b.op(Opcode::MakeOptionNone, 30);
  b.op(Opcode::MakeOptionSome, 31, 1);
  b.op(Opcode::MakeResultOk, 32, 2);
  b.op(Opcode::MakeResultErr, 33, 20);

  const int body = 20 + r.range(60);
  int prints = 0;
  for (int n = 0; n < body; ++n) {
    const int d = ireg(r), x = ireg(r), y = ireg(r);
    const int s = 20 + r.range(4);
    switch (r.range(22)) {
      case 0:
      case 1:
      case 2: {
        const Opcode o = kArith[r.range(5)];
        if ((o == Opcode::Div || o == Opcode::Mod) && !allow_faults) {
          b.op(Opcode::LoadImm, 40, 1 + r.range(9));
          b.op(o, d, x, 40);
        } else {
          b.op(o, d, x, y);
        }
        break;
      }
      case 3:
        b.op(kCmp[r.range(6)], d, x, y);
        break;
      case 4:
        b.op(kTrit[r.range(3)], d, x, y);
        break;
      case 5:
        b.op(r.chance(50) ? Opcode::Neg : Opcode::TNot, d, x);
        break;
      case 6:
        b.op(r.chance(50) ? Opcode::Inc : Opcode::Dec, d);
        break;
      case 7:
        b.op(Opcode::Mov, d, x);
        break;
      case 8:
        b.op(Opcode::Cmp, x, y);
        b.op(Opcode::SetF, d);
        break;
      case 9:
        b.op(Opcode::LoadImm, d, r.range(2), 0, LiteralKind::Bool);
        break;
      case 10:
        b.op(Opcode::Push, x);
        b.op(Opcode::Push, s);
        b.op(Opcode::Pop, 20 + r.range(4));
        b.op(Opcode::Pop, d);
        break;
      case 11: {
        const Opcode j[] = {Opcode::JumpIfZero, Opcode::JumpIfNotZero, Opcode::JumpIfNegative,
                            Opcode::JumpIfPositive};
        const Opcode o = j[r.range(4)];
        b.op(o, b.at() + 2, x);
        b.op(Opcode::Add, d, x, y);
        break;
      }
      case 12: {
        // Counted loop.
        b.op(Opcode::LoadImm, 41, 1 + r.range(6));
        const int top = b.at();
        b.op(Opcode::Add, d, d, x == d ? 41 : x);
        b.op(Opcode::Dec, 41);
        b.op(Opcode::JumpIfNotZero, top, 41);
        break;
      }
      case 13: {
        // Call a helper placed inline and jump over it.
        const int fn = b.at() + 3;
        b.op(Opcode::LoadImm, 42, fn);
        b.op(Opcode::Call, 0, 42);
        b.op(Opcode::Jump, fn + 2);
        b.op(Opcode::Sub, d, x, y);
        b.op(Opcode::Ret);
        break;
      }
      case 14:
        b.op(Opcode::StrLen, d, s);
        break;
      case 15:
        b.op(Opcode::StrEmpty, d, s);
        break;
      case 16:
        b.op(kCmp[r.range(6)], d, s, 20 + r.range(4));
        break;
      case 17:
        b.op(Opcode::MakeOptionSome, 31, r.chance(70) ? x : s);
        b.op(Opcode::OptionIsSome, d, r.chance(50) ? 30 : 31);
        b.op(Opcode::OptionUnwrap, 43, 31);
        break;
      case 18:
        b.op(Opcode::MakeResultOk, 32, x);
        b.op(Opcode::ResultIsOk, d, r.chance(50) ? 32 : 33);
        b.op(Opcode::ResultUnwrapOk, d, 32);
        b.op(Opcode::ResultUnwrapErr, s, 33);
        break;
      case 19:
        b.op(Opcode::Cmp, s, 20 + r.range(4));
        b.op(Opcode::SetF, d);
        break;
      case 20:
        if (prints++ < 20) {
          const int pick = r.range(4);
          b.op(Opcode::Print, pick == 0 ? s : pick == 1 ? 30 + r.range(4) : x);
        } else {
          b.op(Opcode::Nop);
        }
        break;
      default:
        if (allow_faults && r.chance(20)) {
          b.op(Opcode::Add, d, s, x);
        } else {
          b.op(Opcode::Mov, 0, x);
        }
        break;
    }
  }
  for (int i = 0; i < 12; ++i) b.op(Opcode::Print, i < 8 ? 1 + i : 73 + i);
  b.op(Opcode::Halt);
  return b.p;
}

GuestProgram to_guest(const t81::tisc::Program& p) {
  GuestProgram g;
  g.name = "gen";
  g.instructions = static_cast<std::uint32_t>(p.insns.size());
  g.code.resize(p.insns.size() * subset::kInsnBytes);
  for (std::size_t i = 0; i < p.insns.size(); ++i) {
    const auto& in = p.insns[i];
    subset::Insn s{};
    s.op = static_cast<std::uint8_t>(in.opcode);
    s.kind = static_cast<std::uint8_t>(in.literal_kind);
    s.a = in.a;
    s.b = in.b;
    s.c = in.c;
    subset::encode_insn(s, g.code.data() + i * subset::kInsnBytes);
  }
  g.symbols.assign(4, 0);
  subset::write_le(g.symbols.data(), p.symbol_pool.size(), 4);
  for (const auto& sym : p.symbol_pool) {
    g.symbols.push_back(static_cast<std::uint8_t>(sym.size()));
    g.symbols.push_back(0);
    g.symbols.insert(g.symbols.end(), sym.begin(), sym.end());
  }
  return g;
}

}  // namespace

int main() {
  Governance gov;
  Failure f;
  if (!load_governance("(policy (tier 1) (max-instructions 100000))", gov, f)) {
    std::fprintf(stderr, "%s\n", f.message.c_str());
    return 1;
  }
  int failures = 0, agreed = 0, faulted = 0;
  for (std::uint64_t seed = 1; seed <= 300; ++seed) {
    const bool allow_faults = seed > 200;
    Payload payload;
    payload.program = generate(seed, allow_faults);
    payload.digest = sha_hex(std::to_string(seed));
    Execution host, guest;
    if (!execute_host(payload, gov, gov.max_steps, host, f) ||
        !evaluate_guest_program(to_guest(payload.program), gov.max_steps, gov.max_stack, guest,
                                f)) {
      std::fprintf(stderr, "seed %llu: %s\n", static_cast<unsigned long long>(seed),
                   f.message.c_str());
      ++failures;
      continue;
    }
    if (!allow_faults && !host.ok) {
      std::fprintf(stderr, "seed %llu: unexpected host fault %s\n",
                   static_cast<unsigned long long>(seed), host.json().c_str());
      ++failures;
      continue;
    }
    if (!same_result(host, guest)) {
      std::fprintf(stderr, "seed %llu:\n  host  %s\n  guest %s\n",
                   static_cast<unsigned long long>(seed), host.json().c_str(),
                   guest.json().c_str());
      ++failures;
      continue;
    }
    if (host.ok) {
      GuestProgram prepared;
      if (!prepare_guest_program(payload, gov, host, "gen", prepared, f)) {
        std::fprintf(stderr, "seed %llu: %s\n", static_cast<unsigned long long>(seed),
                     f.message.c_str());
        ++failures;
        continue;
      }
      // Both interpreters stop at the same point when the budget runs out.
      Execution host_cut, guest_cut;
      const std::uint64_t cut = host.steps / 2;
      if (!execute_host(payload, gov, cut, host_cut, f) ||
          !evaluate_guest_program(prepared, cut, gov.max_stack, guest_cut, f) ||
          host_cut.status != "StepLimit" || !same_result(host_cut, guest_cut)) {
        std::fprintf(stderr, "seed %llu budget %llu:\n  host  %s\n  guest %s\n",
                     static_cast<unsigned long long>(seed), static_cast<unsigned long long>(cut),
                     host_cut.json().c_str(), guest_cut.json().c_str());
        ++failures;
        continue;
      }
      ++agreed;
    } else {
      ++faulted;
    }
  }
  if (guest_tier_budget(1000, 1, 5) != 200 || guest_tier_budget(1000, 5, 5) != 1000 ||
      guest_tier_budget(2, 1, 5) != 1) {
    std::fprintf(stderr, "tier_budget mismatch\n");
    ++failures;
  }
  std::printf("%d programs agreed, %d faults agreed, %d failures\n", agreed, faulted, failures);
  return failures == 0 && agreed >= 200 && faulted > 0 ? 0 : 1;
}
