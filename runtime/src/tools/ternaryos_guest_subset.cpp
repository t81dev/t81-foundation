// Guest TISC subset host interpreter and CanonFS store builder (depends on kernel subset).

#include "cli/cli/core/mcp_internal/mcp_json.hpp"
#include "cli/cli/core/ternaryos_core.hpp"
#include "runtime/kernel/axion/shell/tisc_subset.hpp"
#include "t81/isa/program.hpp"

#include <algorithm>
#include <cstring>
#include <memory>
#include <vector>

namespace t81::cli::ternos {

namespace {

namespace subset = t81::ternaryos::subset;

bool fail(Failure& err, std::string code, std::string message, std::string rule = {}) {
  err.code = std::move(code);
  err.message = std::move(message);
  err.rule = std::move(rule);
  return false;
}

}  // namespace

bool evaluate_guest_program(const GuestProgram& program, std::uint64_t steps,
                            std::uint32_t max_stack, Execution& out, Failure& err) {
  subset::Symbols symbols{};
  if (!subset::decode_symbols(program.symbols.data(),
                              static_cast<std::uint32_t>(program.symbols.size()), symbols)) {
    return fail(err, "ERR_GUEST_UNSUPPORTED", "string literals exceed the guest limit");
  }
  std::vector<subset::Insn> decoded(program.instructions);
  for (std::uint32_t i = 0; i < program.instructions; ++i) {
    decoded[i] = subset::decode_insn(program.code.data() + i * subset::kInsnBytes);
  }
  auto state = std::make_unique<subset::State>();
  const auto st = subset::run(decoded.data(), program.instructions,
                              static_cast<std::uint32_t>(steps), max_stack, *state, &symbols);
  out = Execution{};
  out.ok = st == subset::Status::Ok;
  out.status = subset::status_name(st);
  out.steps = state->steps;
  out.r2 = state->regs[2];
  Bytes text(subset::kMaxRender);
  for (std::uint32_t i = 0; i < state->print_count; ++i) {
    subset::Render r{text.data(), subset::kMaxRender, 0, false};
    if (!subset::render_value(*state, state->print_tags[i], state->prints[i], r) || r.full) {
      return fail(err, "ERR_GUEST_UNSUPPORTED", "printed value cannot be rendered by the guest");
    }
    out.output.emplace_back(text.begin(), text.begin() + r.len);
  }
  return true;
}

bool prepare_guest_program(const Payload& payload, const Governance& gov, const Execution& host,
                           const std::string& name, GuestProgram& out, Failure& err) {
  if (name.empty() || name.size() >= subset::kNameBytes || !valid_name(name)) {
    return fail(err, "ERR_GUEST_NAME", "guest program names are 1-23 of [A-Za-z0-9._-]");
  }
  const auto& insns = payload.program.insns;
  if (insns.size() > subset::kMaxInsns) {
    return fail(err, "ERR_GUEST_UNSUPPORTED",
                "program has " + std::to_string(insns.size()) + " instructions; guest limit is " +
                    std::to_string(subset::kMaxInsns));
  }
  if (!host.ok) {
    return fail(err, "ERR_GUEST_UNSUPPORTED", "host T81VM run failed with " + host.status);
  }
  out = GuestProgram{};
  out.name = name;
  out.digest = payload.digest;
  out.inputs = payload.inputs;
  out.instructions = static_cast<std::uint32_t>(insns.size());
  out.code.resize(insns.size() * subset::kInsnBytes);
  bool uses_symbols = false;
  for (std::size_t i = 0; i < insns.size(); ++i) {
    const auto& in = insns[i];
    subset::Insn s{};
    s.op = static_cast<std::uint8_t>(in.opcode);
    s.kind = static_cast<std::uint8_t>(in.literal_kind);
    s.a = in.a;
    s.b = in.b;
    s.c = in.c;
    if (!subset::supported(s)) {
      static const char* const kKinds[] = {"Int",    "Bool",  "Float",   "Fraction", "Symbol",
                                           "Tensor", "Shape", "Complex", "BigInt"};
      std::string what(t81::tisc::opcode_name(in.opcode));
      if (s.kind > 1 && s.kind < std::size(kKinds)) what += std::string(" ") + kKinds[s.kind];
      return fail(
          err, "ERR_GUEST_UNSUPPORTED",
          "instruction " + std::to_string(i) + " (" + what + ") is outside the guest TISC subset");
    }
    uses_symbols = uses_symbols || s.kind == subset::TagSymbol;
    subset::encode_insn(s, out.code.data() + i * subset::kInsnBytes);
  }
  if (uses_symbols) {
    const auto& pool = payload.program.symbol_pool;
    out.symbols.assign(4, 0);
    subset::write_le(out.symbols.data(), pool.size(), 4);
    for (const auto& sym : pool) {
      if (sym == "std.sys.proof" || sym == "std.io.stream" || sym == "std.io.net" ||
          sym == "std.async.thread" || sym == "std.async.promise") {
        return fail(err, "ERR_GUEST_UNSUPPORTED",
                    "runtime token " + sym + " is outside the guest subset");
      }
      if (sym.size() > subset::kSymbolBytes) {
        return fail(err, "ERR_GUEST_UNSUPPORTED", "string literal exceeds the guest limit");
      }
      out.symbols.push_back(static_cast<std::uint8_t>(sym.size()));
      out.symbols.push_back(static_cast<std::uint8_t>(sym.size() >> 8));
      out.symbols.insert(out.symbols.end(), sym.begin(), sym.end());
    }
  }
  Execution e;
  if (!evaluate_guest_program(out, gov.max_steps, gov.max_stack, e, err)) return false;
  if (!same_result(e, host)) {
    return fail(err, "ERR_GUEST_UNSUPPORTED",
                "guest subset interpreter disagrees with T81VM (" + e.status + ", steps " +
                    std::to_string(e.steps) + " vs " + std::to_string(host.steps) + ")");
  }
  out.expected = std::move(e);
  return true;
}

Bytes build_store_image(const Governance& gov, const std::vector<GuestProgram>& programs,
                        std::uint32_t flags, const std::string& script, const Bytes& base) {
  Bytes img = base;
  if (img.size() < (4u << 20)) img.resize(4u << 20, 0);
  std::memcpy(img.data(), "CST1", 4);
  std::fill(img.begin() + subset::kDirLba * 512,
            img.begin() + (subset::kScriptLba + subset::kScriptSectors) * 512, 0);
  std::uint8_t* dir = img.data() + subset::kDirLba * 512;
  std::memcpy(dir, "T8SG", 4);
  subset::write_le(dir + 4, programs.size(), 4);
  subset::write_le(dir + 8, gov.max_steps, 4);
  subset::write_le(dir + 12, gov.max_stack, 4);
  subset::write_le(dir + 16, static_cast<std::uint64_t>(gov.max_tier), 4);
  subset::write_le(dir + 20, flags, 4);
  Bytes digest;
  mcp_detail::decode_hex_bytes(gov.digest, digest);
  std::memcpy(dir + 24, digest.data(), 64);
  subset::write_le(dir + 88, script.size(), 4);
  for (std::size_t i = 0; i < programs.size(); ++i) {
    const auto& p = programs[i];
    const std::uint32_t lba =
        subset::kDirLba + 1 + static_cast<std::uint32_t>(i) * subset::kProgramSectors;
    std::uint8_t* code = img.data() + lba * 512;
    if (!p.code.empty()) std::memcpy(code, p.code.data(), p.code.size());
    std::uint8_t* e = dir + subset::kEntriesOffset + i * subset::kEntryBytes;
    std::memcpy(e, p.name.data(), p.name.size());
    subset::write_le(e + 24, lba, 4);
    subset::write_le(e + 28, p.instructions, 4);
    std::uint64_t sum = subset::fnv1a(code, p.instructions * subset::kInsnBytes);
    if (!p.symbols.empty()) {
      std::memcpy(code + subset::kSymbolOffset, p.symbols.data(), p.symbols.size());
      sum = subset::fnv1a(p.symbols.data(), static_cast<std::uint32_t>(p.symbols.size()), sum);
      subset::write_le(e + 72, p.symbols.size(), 4);
    }
    subset::write_le(e + 32, sum, 8);
    Bytes pd;
    mcp_detail::decode_hex_bytes(p.digest, pd);
    std::memcpy(e + 40, pd.data(), 32);
  }
  if (!script.empty())
    std::memcpy(img.data() + subset::kScriptLba * 512, script.data(), script.size());
  return img;
}

}  // namespace t81::cli::ternos