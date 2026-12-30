#include "cli/cli/core/ternaryos_core.hpp"

#include "cli/cli/core/mcp_internal/mcp_policy_eval.hpp"
#include "cli/cli/core/mcp_internal/mcp_tisc_subgraph.hpp"
#include "cli/cli/core/process_capture.hpp"
#include "cli/cli/logging.hpp"
#include "t81/axion/reasons.hpp"
#include "t81/canonfs/canon_driver.hpp"
#include "t81/cli/driver.hpp"
#include "t81/crypto/sha3.hpp"
#include "t81/frontend/lexer.hpp"
#include "t81/isa/binary_io.hpp"
#include "t81/vm/vm.hpp"
#include "vm/dualrail_telemetry.hpp"

#include <algorithm>
#include <cctype>
#include <charconv>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <memory>
#include <random>
#include <span>
#include <sstream>
#include <stdexcept>

namespace t81::cli::ternos {

namespace subset = t81::ternaryos::subset;

std::string hex_of(const std::uint8_t* data, std::size_t n) {
  static constexpr char kHex[] = "0123456789abcdef";
  std::string out;
  out.reserve(n * 2);
  for (std::size_t i = 0; i < n; ++i) {
    out.push_back(kHex[data[i] >> 4]);
    out.push_back(kHex[data[i] & 15]);
  }
  return out;
}

std::string sha_hex(const Bytes& bytes) { return t81::crypto::sha3_512_hex(bytes); }

std::string sha_hex(std::string_view text) {
  return t81::crypto::sha3_512_hex(std::span<const std::uint8_t>(
      reinterpret_cast<const std::uint8_t*>(text.data()), text.size()));
}

Bytes to_bytes(std::string_view text) { return Bytes(text.begin(), text.end()); }
std::string to_text(const Bytes& bytes) { return std::string(bytes.begin(), bytes.end()); }

namespace {

// Length of a valid UTF-8 sequence at s[i], or 0.
std::size_t utf8_len(std::string_view s, std::size_t i) {
  const auto c = static_cast<unsigned char>(s[i]);
  if (c < 0x80) return 1;
  std::size_t n = 0;
  std::uint32_t cp = 0;
  if ((c & 0xE0) == 0xC0) {
    n = 2;
    cp = c & 0x1F;
  } else if ((c & 0xF0) == 0xE0) {
    n = 3;
    cp = c & 0x0F;
  } else if ((c & 0xF8) == 0xF0) {
    n = 4;
    cp = c & 0x07;
  } else {
    return 0;
  }
  if (i + n > s.size()) return 0;
  for (std::size_t k = 1; k < n; ++k) {
    const auto d = static_cast<unsigned char>(s[i + k]);
    if ((d & 0xC0) != 0x80) return 0;
    cp = (cp << 6) | (d & 0x3F);
  }
  if ((n == 2 && cp < 0x80) || (n == 3 && cp < 0x800) || (n == 4 && cp < 0x10000) ||
      cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF)) {
    return 0;
  }
  return n;
}

}  // namespace

bool is_text(const Bytes& bytes) {
  const std::string_view s(reinterpret_cast<const char*>(bytes.data()), bytes.size());
  for (std::size_t i = 0; i < s.size();) {
    const auto c = static_cast<unsigned char>(s[i]);
    if (c < 0x20 && c != '\n' && c != '\r' && c != '\t') return false;
    const std::size_t n = utf8_len(s, i);
    if (n == 0) return false;
    i += n;
  }
  return true;
}

std::string q(std::string_view text) {
  std::string clean;
  clean.reserve(text.size());
  for (std::size_t i = 0; i < text.size();) {
    const std::size_t n = utf8_len(text, i);
    if (n == 0) {
      clean += "\xEF\xBF\xBD";
      ++i;
    } else {
      clean.append(text.substr(i, n));
      i += n;
    }
  }
  return "\"" + mcp_detail::json_escape_mcp(clean) + "\"";
}

std::string json_array(const std::vector<std::string>& raw_items) {
  std::string out = "[";
  for (std::size_t i = 0; i < raw_items.size(); ++i) {
    if (i != 0) out += ",";
    out += raw_items[i];
  }
  return out + "]";
}

std::string json_strings(const std::vector<std::string>& items) {
  std::vector<std::string> raw;
  raw.reserve(items.size());
  for (const auto& item : items) raw.push_back(q(item));
  return json_array(raw);
}

std::string trim(std::string_view text) {
  while (!text.empty() && std::isspace(static_cast<unsigned char>(text.front()))) {
    text.remove_prefix(1);
  }
  while (!text.empty() && std::isspace(static_cast<unsigned char>(text.back()))) {
    text.remove_suffix(1);
  }
  return std::string(text);
}

std::vector<std::string> split_lines(std::string_view text) {
  std::vector<std::string> lines;
  std::size_t pos = 0;
  while (pos < text.size()) {
    std::size_t end = text.find('\n', pos);
    if (end == std::string_view::npos) end = text.size();
    std::string_view line = text.substr(pos, end - pos);
    if (!line.empty() && line.back() == '\r') line.remove_suffix(1);
    lines.emplace_back(line);
    pos = end + 1;
  }
  return lines;
}

bool parse_u64(std::string_view text, std::uint64_t& out) {
  if (text.empty()) return false;
  const auto res = std::from_chars(text.data(), text.data() + text.size(), out);
  return res.ec == std::errc() && res.ptr == text.data() + text.size();
}

bool valid_name(std::string_view name) {
  if (name.empty() || name.size() > 64 || name.front() == '.' || name.front() == '-') {
    return false;
  }
  return std::all_of(name.begin(), name.end(), [](char c) {
    return std::isalnum(static_cast<unsigned char>(c)) || c == '-' || c == '_' || c == '.';
  });
}

Obj& Obj::raw(std::string_view key, std::string_view value) {
  if (!body_.empty()) body_ += ",";
  body_ += q(key);
  body_ += ":";
  body_ += value;
  return *this;
}
Obj& Obj::str(std::string_view key, std::string_view value) { return raw(key, q(value)); }
Obj& Obj::num(std::string_view key, std::int64_t value) { return raw(key, std::to_string(value)); }
Obj& Obj::flag(std::string_view key, bool value) { return raw(key, value ? "true" : "false"); }

const JsonNode* field(const JsonNode& node, const std::string& key) {
  if (node.kind != JsonNode::Kind::Object) return nullptr;
  const auto it = node.obj.find(key);
  return it == node.obj.end() ? nullptr : &it->second;
}

bool parse_json(std::string_view text, JsonNode& out) {
  out = JsonNode{};
  mcp_detail::ScopedJsonParser parser(text);
  return parser.parse(out);
}

bool read_any(const fs::path& path, Bytes& out, std::uint64_t limit) {
  std::error_code ec;
  if (!fs::is_regular_file(path, ec)) return false;
  const auto size = fs::file_size(path, ec);
  if (ec || size > limit) return false;
  std::ifstream in(path, std::ios::binary);
  if (!in) return false;
  out.resize(static_cast<std::size_t>(size));
  if (size != 0) {
    in.read(reinterpret_cast<char*>(out.data()), static_cast<std::streamsize>(size));
  }
  return static_cast<bool>(in) || size == 0;
}

bool write_any(const fs::path& path, const Bytes& data) {
  std::error_code ec;
  if (fs::is_symlink(path, ec)) return false;
  fs::path tmp = path;
  tmp += ".tmp" + std::to_string(std::random_device{}());
  {
    std::ofstream out(tmp, std::ios::binary | std::ios::trunc);
    if (!out) return false;
    if (!data.empty()) {
      out.write(reinterpret_cast<const char*>(data.data()),
                static_cast<std::streamsize>(data.size()));
    }
    out.close();
    if (!out) {
      fs::remove(tmp, ec);
      return false;
    }
  }
  fs::rename(tmp, path, ec);
  if (ec) {
    std::error_code ignore;
    fs::remove(tmp, ignore);
    return false;
  }
  return true;
}

TempDir::TempDir() {
  std::error_code ec;
  const fs::path base = fs::canonical(fs::temp_directory_path(), ec);
  if (ec) throw std::runtime_error("no temporary directory");
  std::random_device rd;
  for (int i = 0; i < 16; ++i) {
    const fs::path candidate =
        base / ("t81-ternaryos-" + std::to_string(rd()) + "-" + std::to_string(rd()));
    if (fs::create_directory(candidate, ec) && !ec) {
      fs::permissions(candidate, fs::perms::owner_all, fs::perm_options::replace, ec);
      path_ = candidate;
      return;
    }
  }
  throw std::runtime_error("could not create temporary directory");
}

TempDir::~TempDir() {
  std::error_code ec;
  if (!path_.empty()) fs::remove_all(path_, ec);
}

// ── Policy ───────────────────────────────────────────────────────────────────

namespace {

struct Clause {
  std::string key;
  std::string text;
};

// Splits a validated `(policy ...)` into its top-level clauses.
std::vector<Clause> split_clauses(std::string_view text) {
  std::vector<Clause> out;
  int depth = 0;
  bool in_str = false;
  std::size_t start = 0;
  for (std::size_t i = 0; i < text.size(); ++i) {
    const char c = text[i];
    if (c == '"') {
      in_str = !in_str;
      continue;
    }
    if (in_str) continue;
    if (c == '(') {
      ++depth;
      if (depth == 2) start = i;
    } else if (c == ')') {
      if (depth == 2) {
        Clause cl;
        cl.text = std::string(text.substr(start, i - start + 1));
        t81::axion::detail::PolicyLexer lex(std::string_view(cl.text).substr(1));
        cl.key = lex.next().text;
        out.push_back(std::move(cl));
      }
      --depth;
      if (depth == 0) break;
    }
  }
  return out;
}

const char* const kControlKeys[] = {
    "allow-cmd",
    "defer-cmd",
    "deny-cmd",
    "allow-path",
    "defer-path",
    "deny-path",
    "require-prog-sha3-512",
    "enforcement-mode",
    "action-policy",
    "crypto-epoch",
    "block-advisory",
    "kev-block",
    "defer-advisory",
    "elevation-grant",
    "ternaryos-grant",
    "ternaryos-deny",
    "ternaryos-max-tier",
    "ternaryos-agent",
};

bool fail(Failure& err, std::string code, std::string message, std::string rule = {}) {
  err.code = std::move(code);
  err.message = std::move(message);
  err.rule = std::move(rule);
  return false;
}

template <typename Match>
Verdict evaluate(const Governance& gov, const std::string& kind, Match match) {
  for (const auto& pat : gov.get("deny-" + kind)) {
    if (match(pat)) return {-1, "deny-" + kind + ":" + pat};
  }
  for (const auto& pat : gov.get("defer-" + kind)) {
    if (match(pat)) return {0, "defer-" + kind + ":" + pat};
  }
  const auto allow = gov.get("allow-" + kind);
  for (const auto& pat : allow) {
    if (match(pat)) return {1, "allow-" + kind + ":" + pat};
  }
  if (!allow.empty()) return {-1, "no-matching-allow-" + kind};
  return {1, ""};
}

}  // namespace

std::vector<std::string> Governance::get(const std::string& key) const {
  const auto it = rules.find(key);
  return it == rules.end() ? std::vector<std::string>{} : it->second;
}

Verdict Governance::command(std::string_view cmd) const {
  return evaluate(*this, "cmd",
                  [&](const std::string& pat) { return mcp_detail::glob_match_cmd(pat, cmd); });
}

Verdict Governance::path(std::string_view rel) const {
  return evaluate(*this, "path",
                  [&](const std::string& pat) { return mcp_detail::glob_match_path(pat, rel); });
}

bool Governance::program_pinned(const std::string& digest_hex) const {
  const auto pins = get("require-prog-sha3-512");
  if (pins.empty()) return true;
  for (const auto& pin : pins) {
    if (pin == digest_hex || pin == "sha3-512:" + digest_hex) return true;
  }
  return false;
}

bool Governance::denies(const std::string& capability) const {
  const auto denied = get("ternaryos-deny");
  return std::find(denied.begin(), denied.end(), capability) != denied.end();
}

std::string Governance::vm_policy(std::uint64_t steps, const std::string& extra) const {
  std::string out = "(policy";
  for (const auto& [key, clause] : vm_clauses) {
    if (key == "max-instructions") continue;
    out += " " + clause;
  }
  out += " (max-instructions " + std::to_string(steps) + ")";
  out += extra;
  return out + ")";
}

std::string Governance::describe() const {
  Obj r;
  for (const auto& [key, values] : rules) r.raw(key, json_strings(values));
  return Obj()
      .str("policy_sha3_512", "sha3-512:" + digest)
      .num("vm_required_tier", policy.tier)
      .num("max_session_tier", max_tier)
      .num("max_instructions", static_cast<std::int64_t>(max_steps))
      .num("max_stack", max_stack)
      .str("enforcement_mode", mode)
      .str("crypto_epoch", crypto_epoch)
      .flag("mutable", false)
      .raw("rules", r.done())
      .done();
}

std::string default_policy_text() {
  return "(policy (tier 1) (max-instructions 100000) "
         "(require-axion-event (reason \"enforcement-mode:fail-closed\")))";
}

bool load_governance(const std::string& text, Governance& out, Failure& err) {
  out = Governance{};
  try {
    auto parsed = t81::axion::parse_policy(text);
    if (!parsed.has_value()) return fail(err, "ERR_POLICY_INVALID", parsed.error());
    out.policy = parsed.value();
  } catch (const std::exception& e) {
    return fail(err, "ERR_POLICY_INVALID", e.what());
  }
  out.text = text;
  out.digest = sha_hex(text);
  const auto& p = out.policy;
  if (p.max_instructions) {
    if (*p.max_instructions <= 0) {
      return fail(err, "ERR_POLICY_INVALID", "max-instructions must be positive");
    }
    out.max_steps =
        std::min<std::uint64_t>(static_cast<std::uint64_t>(*p.max_instructions), 1000000ull);
  }
  if (p.max_stack) {
    if (*p.max_stack < 0) return fail(err, "ERR_POLICY_INVALID", "max-stack must be >= 0");
    out.max_stack =
        static_cast<std::uint32_t>(std::min<std::int64_t>(*p.max_stack, subset::kStackWords));
  }
  if (p.max_recursion && *p.max_recursion < 0) {
    return fail(err, "ERR_POLICY_INVALID", "max-recursion must be >= 0");
  }

  for (const auto& clause : split_clauses(text)) {
    bool control = false;
    if (clause.key == "require-axion-event") {
      auto one = t81::axion::parse_policy("(policy " + clause.text + ")");
      if (!one.has_value() || one.value().axion_event_requirements.size() != 1) {
        return fail(err, "ERR_POLICY_INVALID", "unreadable require-axion-event clause");
      }
      const std::string reason = one.value().axion_event_requirements.front().reason;
      const auto colon = reason.find(':');
      if (colon != std::string::npos) {
        const std::string key = reason.substr(0, colon);
        const std::string value = reason.substr(colon + 1);
        for (const char* known : kControlKeys) {
          if (key != known) continue;
          if (value.empty()) {
            return fail(err, "ERR_POLICY_INVALID", "empty directive value", reason);
          }
          out.rules[key].push_back(value);
          control = true;
          break;
        }
        if (!control && key.starts_with("ternaryos-")) {
          return fail(err, "ERR_POLICY_INVALID", "unknown ternaryos directive", reason);
        }
      }
    }
    if (!control) out.vm_clauses.emplace_back(clause.key, clause.text);
  }

  for (const auto& m : out.get("enforcement-mode")) {
    if (mcp_detail::mode_rank(m) < 0) {
      return fail(err, "ERR_POLICY_INVALID", "unknown enforcement-mode", m);
    }
    out.mode = m;
  }
  for (const auto& a : out.get("action-policy")) {
    const auto eq = a.find('=');
    if (eq == std::string::npos || mcp_detail::mode_rank(a.substr(eq + 1)) < 0) {
      return fail(err, "ERR_POLICY_INVALID", "malformed action-policy", a);
    }
  }
  int best = -1;
  for (const auto& e : out.get("crypto-epoch")) {
    const int rank = mcp_detail::crypto_epoch_rank(e);
    if (rank < 0) return fail(err, "ERR_POLICY_INVALID", "unknown crypto-epoch", e);
    if (rank > best) {
      best = rank;
      out.crypto_epoch = e;
    }
  }
  for (const auto& t : out.get("ternaryos-max-tier")) {
    std::uint64_t v = 0;
    if (!parse_u64(t, v) || v < 1 || v > 5) {
      return fail(err, "ERR_POLICY_INVALID", "ternaryos-max-tier must be 1-5", t);
    }
    out.max_tier = std::min(out.max_tier, static_cast<int>(v));
  }
  for (const char* key : {"ternaryos-grant", "ternaryos-deny"}) {
    for (const auto& c : out.get(key)) {
      static const std::vector<std::string> kKnown = {"read",   "write",   "run",    "export",
                                                      "remove", "service", "elevate"};
      if (std::find(kKnown.begin(), kKnown.end(), c) == kKnown.end()) {
        return fail(err, "ERR_POLICY_INVALID", "unknown capability", c);
      }
    }
  }
  // TernaryOS always enforces; a weaker declared mode does not relax gating.
  return true;
}

// ── Programs ─────────────────────────────────────────────────────────────────

namespace {

bool serialize(t81::tisc::Program program, Payload& out, Failure& err) {
  try {
    TempDir dir;
    const fs::path file = dir.path() / "program.tisc";
    t81::tisc::save_program(program, file.string());
    if (!read_any(file, out.bytes)) {
      return fail(err, "ERR_PROGRAM_ENCODE", "could not serialize program");
    }
  } catch (const std::exception& e) {
    return fail(err, "ERR_PROGRAM_ENCODE", e.what());
  }
  out.program = std::move(program);
  out.digest = sha_hex(out.bytes);
  return true;
}

std::vector<Param> main_params(const std::string& source) {
  using T = t81::frontend::TokenType;
  t81::frontend::Lexer lexer(source);
  const auto toks = lexer.all_tokens();
  std::vector<Param> out;
  for (std::size_t i = 0; i + 2 < toks.size(); ++i) {
    if (toks[i].type != T::Fn || toks[i + 1].lexeme != "main" || toks[i + 2].type != T::LParen) {
      continue;
    }
    std::size_t k = i + 3;
    while (k < toks.size() && toks[k].type != T::RParen) {
      Param p;
      p.name = std::string(toks[k].lexeme);
      ++k;
      if (k < toks.size() && toks[k].type == T::Colon) ++k;
      int depth = 0;
      for (; k < toks.size(); ++k) {
        const T t = toks[k].type;
        if (depth == 0 && (t == T::Comma || t == T::RParen)) break;
        if (t == T::LBracket || t == T::LParen) ++depth;
        if (t == T::RBracket || t == T::RParen) --depth;
        p.type += toks[k].lexeme;
      }
      out.push_back(std::move(p));
      if (k < toks.size() && toks[k].type == T::Comma) ++k;
    }
    break;
  }
  return out;
}

}  // namespace

std::string params_json(const std::vector<Param>& params) {
  std::vector<std::string> items;
  for (const auto& p : params)
    items.push_back(Obj().str("name", p.name).str("type", p.type).done());
  return json_array(items);
}

std::vector<Param> params_from_json(const JsonNode* node) {
  std::vector<Param> out;
  if (node == nullptr || node->kind != JsonNode::Kind::Array) return out;
  for (const auto& p : node->arr) {
    out.push_back({mcp_detail::arg_str(p, "name"), mcp_detail::arg_str(p, "type")});
  }
  return out;
}

std::string compile_diagnostics_json(const std::string& message) {
  std::vector<std::string> items;
  for (const auto& line : split_lines(message)) {
    if (line.empty() || line.starts_with(" ")) continue;
    std::size_t at = line.find(": error: ");
    std::size_t skip = 9;
    if (at == std::string::npos) {
      at = line.find(": illegal token");
      skip = 2;
    }
    if (at == std::string::npos) continue;
    const std::size_t c2 = line.rfind(':', at - 1);
    if (c2 == std::string::npos || c2 == 0) continue;
    const std::size_t c1 = line.rfind(':', c2 - 1);
    if (c1 == std::string::npos) continue;
    std::uint64_t ln = 0, col = 0;
    if (!parse_u64(std::string_view(line).substr(c1 + 1, c2 - c1 - 1), ln) ||
        !parse_u64(std::string_view(line).substr(c2 + 1, at - c2 - 1), col)) {
      continue;
    }
    std::string item = Obj()
                           .str("file", line.substr(0, c1))
                           .num("line", static_cast<std::int64_t>(ln))
                           .num("column", static_cast<std::int64_t>(col))
                           .str("message", line.substr(at + skip))
                           .done();
    if (std::find(items.begin(), items.end(), item) == items.end()) {
      items.push_back(std::move(item));
    }
  }
  return Obj().raw("diagnostics", json_array(items)).done();
}

bool bind_inputs(Payload& payload, const std::vector<std::string>& args, Failure& err) {
  using t81::tisc::LiteralKind;
  using t81::tisc::Opcode;
  const auto& params = payload.params;
  if (args.empty() && params.empty()) return true;
  if (params.empty()) {
    return fail(err, "ERR_INPUT",
                "this program declares no main parameters; inputs need a T81Lang main with "
                "parameters");
  }
  if (args.size() != params.size()) {
    std::string sig;
    for (const auto& p : params) sig += (sig.empty() ? "" : ", ") + p.name + ": " + p.type;
    return fail(err, "ERR_INPUT",
                "main(" + sig + ") takes " + std::to_string(params.size()) + " inputs, got " +
                    std::to_string(args.size()));
  }
  t81::tisc::Program program = payload.program;
  auto& code = program.insns;
  const bool entry = code.size() > 4 && code[0].opcode == Opcode::LoadImm && code[0].a == 1 &&
                     code[0].literal_kind == LiteralKind::Int && code[1].opcode == Opcode::Call &&
                     code[1].b == 1 && code[0].b >= 4 &&
                     static_cast<std::size_t>(code[0].b) + params.size() < code.size();
  if (!entry) return fail(err, "ERR_INPUT", "program entry point does not accept inputs");
  const auto main_at = static_cast<std::size_t>(code[0].b);
  for (std::size_t i = 0; i <= params.size(); ++i) {
    if (code[main_at + i].opcode != Opcode::Pop) {
      return fail(err, "ERR_INPUT", "program entry point does not match its parameters");
    }
  }
  const t81::tisc::Insn load_main = code[0];
  t81::tisc::Insn jump;
  jump.opcode = Opcode::Jump;
  jump.a = static_cast<std::int32_t>(code.size());
  code[0] = jump;
  std::vector<std::string> bound;
  for (std::size_t i = 0; i < params.size(); ++i) {
    const Param& p = params[i];
    const std::string& v = args[i];
    t81::tisc::Insn load;
    load.opcode = Opcode::LoadImm;
    load.a = 1;
    Obj o;
    o.str("name", p.name).str("type", p.type);
    if (p.type == "i32") {
      std::int32_t n = 0;
      const auto res = std::from_chars(v.data(), v.data() + v.size(), n);
      if (v.empty() || res.ec != std::errc() || res.ptr != v.data() + v.size()) {
        return fail(err, "ERR_INPUT", "input " + p.name + " must be an i32");
      }
      load.b = n;
      o.num("value", n);
    } else if (p.type == "bool") {
      if (v != "true" && v != "false") {
        return fail(err, "ERR_INPUT", "input " + p.name + " must be true or false");
      }
      load.literal_kind = LiteralKind::Bool;
      load.b = v == "true" ? 1 : 0;
      o.flag("value", v == "true");
    } else if (p.type == "T81String") {
      if (v.size() > 1024) return fail(err, "ERR_INPUT", "input " + p.name + " exceeds 1024 bytes");
      if (v.starts_with("std.")) {
        return fail(err, "ERR_INPUT", "input " + p.name + " cannot use the reserved std. prefix");
      }
      auto& pool = program.symbol_pool;
      auto it = std::find(pool.begin(), pool.end(), v);
      if (it == pool.end()) it = pool.insert(pool.end(), v);
      load.literal_kind = LiteralKind::SymbolHandle;
      load.b = static_cast<std::int64_t>(it - pool.begin()) + 1;
      o.str("value", v);
    } else {
      return fail(
          err, "ERR_INPUT",
          "input " + p.name + " has unsupported type " + p.type + "; use i32, bool, or T81String");
    }
    t81::tisc::Insn push;
    push.opcode = Opcode::Push;
    push.a = 1;
    code.push_back(load);
    code.push_back(push);
    bound.push_back(o.done());
  }
  code.push_back(load_main);
  jump.a = 1;
  code.push_back(jump);
  Payload tmp;
  if (!serialize(std::move(program), tmp, err)) return false;
  payload.program = std::move(tmp.program);
  payload.bound_digest = tmp.digest;
  payload.inputs = json_array(bound);
  return true;
}

bool compile_source(const std::string& source, const std::string& name, Payload& out,
                    Failure& err) {
  std::ostringstream diag;
  std::optional<t81::tisc::Program> program;
  {
    const bool saved = g_json_error_mode;
    g_json_error_mode = false;
    auto* old_err = std::cerr.rdbuf(diag.rdbuf());
    auto* old_out = std::cout.rdbuf(diag.rdbuf());
    try {
      program = t81::cli::build_program_from_source(source, name);
    } catch (const std::exception& e) {
      diag << e.what();
    }
    std::cerr.rdbuf(old_err);
    std::cout.rdbuf(old_out);
    g_json_error_mode = saved;
  }
  if (!program || program->insns.empty()) {
    return fail(err, "ERR_COMPILE",
                trim(diag.str()).empty() ? "compilation failed" : trim(diag.str()));
  }
  if (!serialize(std::move(*program), out, err)) return false;
  out.kind = "t81lang";
  out.params = main_params(source);
  return true;
}

bool decode_program(const Bytes& bytes, Payload& out, Failure& err) {
  try {
    TempDir dir;
    PathJail jail;
    jail.roots.push_back(dir.path());
    t81::tisc::Program program;
    std::string code;
    if (!mcp_detail::decode_tisc_program_payload(jail, bytes, program, code) ||
        program.insns.empty()) {
      return fail(err, "ERR_PAYLOAD_INVALID",
                  "payload is not TISC bytecode" + (code.empty() ? "" : " (" + code + ")"));
    }
    out.program = std::move(program);
  } catch (const std::exception& e) {
    return fail(err, "ERR_PAYLOAD_INVALID", e.what());
  }
  out.bytes = bytes;
  out.digest = sha_hex(bytes);
  out.kind = "tisc";
  out.params.clear();
  return true;
}

bool load_payload_bytes(const Bytes& bytes, const std::string& name, Payload& out, Failure& err) {
  if (bytes.empty()) return fail(err, "ERR_PAYLOAD_INVALID", "payload is empty");
  if (is_text(bytes)) return compile_source(to_text(bytes), name, out, err);
  return decode_program(bytes, out, err);
}

bool read_canon_ref(const fs::path& root, const std::string& ref, Bytes& out, Failure& err) {
  constexpr std::string_view kPrefix = "sha3-256:";
  if (!ref.starts_with(kPrefix)) {
    return fail(err, "ERR_PAYLOAD_REF", "CanonFS refs use sha3-256:<hash>");
  }
  std::error_code ec;
  if (!fs::is_directory(root, ec)) {
    return fail(err, "ERR_PAYLOAD_NOT_FOUND", "CanonFS root does not exist: " + root.string());
  }
  try {
    t81::canonfs::CanonRef r;
    r.hash.h = t81::hash::CanonHash81::from_string(ref.substr(kPrefix.size()));
    auto driver = t81::canonfs::make_persistent_driver(root);
    auto res = driver->read_object_bytes(r);
    if (!res) return fail(err, "ERR_PAYLOAD_NOT_FOUND", "CanonFS object not found");
    out.clear();
    for (std::byte b : res.value()) out.push_back(std::to_integer<std::uint8_t>(b));
  } catch (const std::exception& e) {
    return fail(err, "ERR_PAYLOAD_REF", e.what());
  }
  return true;
}

std::string Execution::json() const {
  Obj o;
  o.flag("ok", ok)
      .str("status", status)
      .num("steps", static_cast<std::int64_t>(steps))
      .num("register_2", r2)
      .raw("output", json_strings(output));
  if (!digest.empty()) o.str("execution_sha3_512", "sha3-512:" + digest);
  if (!detail.empty()) o.str("detail", detail);
  return o.done();
}

namespace {

bool run_vm_once(const t81::tisc::Program& program, const std::string& prog_digest,
                 std::uint64_t steps, Execution& out, Failure& err) {
  t81::vm::internal::reset_dualrail_telemetry();
  auto vm = t81::vm::make_interpreter_vm();
  // Keep program storage effects inside this run.
  vm->set_canonfs_driver(
      std::shared_ptr<t81::canonfs::Driver>(t81::canonfs::make_in_memory_driver()));
  vm->load_program(program);
  if (!vm->state().policy.has_value()) {
    return fail(err, "ERR_POLICY_APPLY", "T81VM did not accept the session policy");
  }
  const auto res = vm->run_to_halt(static_cast<std::size_t>(steps) + 2);
  const auto& st = vm->state();
  out = Execution{};
  out.steps = st.trace.size();
  for (const auto& ev : st.axion_log) {
    const std::string_view reason = ev.verdict.reason;
    if (reason.starts_with(t81::axion::reasons::kJitTraceExit) ||
        reason.starts_with(t81::axion::reasons::kJitTraceDeopt)) {
      if (reason.find("executed=") != std::string_view::npos && ev.tag > 0) {
        out.steps += static_cast<std::uint64_t>(ev.tag);
      }
    }
    if (!res.has_value() && ev.verdict.kind == t81::axion::VerdictKind::Deny) {
      out.detail = ev.verdict.reason;
    }
  }
  out.r2 = st.contexts.empty() ? 0 : st.contexts[0].registers[2];
  constexpr std::size_t kMaxLines = 1024, kMaxBytes = 64 * 1024;
  std::size_t bytes = 0;
  bool overflow = false;
  for (const auto& line : st.printed_output) {
    bytes += line.size();
    if (out.output.size() == kMaxLines || bytes > kMaxBytes) {
      overflow = true;
      break;
    }
    out.output.push_back(line);
  }
  if (!res.has_value()) {
    out.status = mcp_detail::trap_name_str(res.error());
    // Report budget exhaustion with the same name the guest interpreter uses.
    if (out.detail.starts_with("Instruction count limit exceeded:")) out.status = "StepLimit";
  } else if (!st.halted) {
    out.status = "StepLimit";
  } else if (overflow) {
    out.status = "OutputLimit";
    out.detail = "output exceeds 1024 lines or 64 KiB";
  } else {
    out.status = "None";
    out.ok = true;
  }
  std::ostringstream d;
  d << prog_digest << '|' << out.status << '|' << out.steps << '|' << out.r2;
  for (const auto& line : out.output) d << '|' << line.size() << ':' << line;
  out.digest = sha_hex(d.str());
  return true;
}

}  // namespace

bool execute_host(const Payload& payload, const Governance& gov, std::uint64_t steps,
                  Execution& out, Failure& err) {
  if (gov.denies("run")) {
    return fail(err, "ERR_CAPABILITY", "policy denies the run capability", "ternaryos-deny:run");
  }
  if (!gov.program_pinned(payload.digest)) {
    return fail(err, "ERR_PROGRAM_NOT_PINNED",
                "program sha3-512:" + payload.digest + " is not pinned by policy",
                "require-prog-sha3-512");
  }
  for (const auto& insn : payload.program.insns) {
    using Op = t81::tisc::Opcode;
    if (insn.opcode == Op::FFICall || insn.opcode == Op::FFIRegister ||
        insn.opcode == Op::FFIPolicySet) {
      return fail(err, "ERR_PROGRAM_FORBIDDEN", "FFI opcodes are not allowed in TernaryOS");
    }
  }
  std::string extra;
  if (!payload.program.axion_policy_text.empty()) {
    bool valid = false;
    try {
      valid = t81::axion::parse_policy(payload.program.axion_policy_text).has_value();
    } catch (...) {
    }
    if (!valid) return fail(err, "ERR_PROGRAM_POLICY", "embedded program policy is invalid");
    for (const auto& clause : split_clauses(payload.program.axion_policy_text)) {
      if (clause.key == "loop") {
        extra += " " + clause.text;
      } else if (clause.key != "tier") {
        return fail(err, "ERR_PROGRAM_POLICY",
                    "program carries its own policy clause '" + clause.key +
                        "'; move it into the session policy");
      }
    }
  }
  t81::tisc::Program program = payload.program;
  program.axion_policy_text = gov.vm_policy(steps, extra);
  try {
    Execution again;
    const std::string& id = payload.bound_digest.empty() ? payload.digest : payload.bound_digest;
    if (!run_vm_once(program, id, steps, out, err)) return false;
    if (!run_vm_once(program, id, steps, again, err)) return false;
    if (again.digest != out.digest) {
      return fail(err, "ERR_NONDETERMINISTIC", "repeated T81VM runs disagreed");
    }
  } catch (const std::exception& e) {
    return fail(err, "ERR_VM", e.what());
  }
  return true;
}

bool same_result(const Execution& a, const Execution& b) {
  return a.status == b.status && a.steps == b.steps && a.r2 == b.r2 && a.output == b.output;
}

bool evaluate_guest_program(const GuestProgram& program, std::uint64_t steps,
                            std::uint32_t max_stack, Execution& out, Failure& err) {
  subset::Symbols symbols{};
  if (!subset::decode_symbols(program.symbols.data(),
                              static_cast<std::uint32_t>(program.symbols.size()), symbols)) {
    return fail(err, "ERR_GUEST_UNSUPPORTED", "string literals exceed the guest limit");
  }
  auto state = std::make_unique<subset::State>();
  const auto st = subset::run(program.code.data(), static_cast<std::uint32_t>(program.code.size()),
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
    out.code.push_back(s);
  }
  const bool uses_symbols = std::any_of(out.code.begin(), out.code.end(), [](const auto& in) {
    return in.kind == subset::TagSymbol;
  });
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

// ── Guest ────────────────────────────────────────────────────────────────────

namespace {

std::string env(const char* name) {
  const char* v = std::getenv(name);
  return v ? std::string(v) : std::string();
}

bool exists_file(const fs::path& p) {
  std::error_code ec;
  return !p.empty() && fs::is_regular_file(p, ec);
}

fs::path find_on_path(const std::string& exe) {
  const std::string path = env("PATH");
#ifdef _WIN32
  const char sep = ';';
  const std::string file = exe + ".exe";
#else
  const char sep = ':';
  const std::string file = exe;
#endif
  std::size_t pos = 0;
  while (pos <= path.size()) {
    std::size_t end = path.find(sep, pos);
    if (end == std::string::npos) end = path.size();
    const fs::path dir(path.substr(pos, end - pos));
    if (!dir.empty() && dir.is_absolute() && exists_file(dir / file)) return dir / file;
    pos = end + 1;
  }
  return {};
}

fs::path first_existing(const std::vector<fs::path>& candidates) {
  for (const auto& c : candidates) {
    if (exists_file(c)) return c;
  }
  return {};
}

std::string qemu_escape(const fs::path& p) {
  std::string out;
  for (char c : p.string()) {
    out.push_back(c);
    if (c == ',') out.push_back(',');
  }
  return out;
}

void put16(Bytes& b, std::size_t at, std::uint32_t v) { subset::write_le(b.data() + at, v, 2); }
void put32(Bytes& b, std::size_t at, std::uint32_t v) { subset::write_le(b.data() + at, v, 4); }

void dir_entry(Bytes& b, std::size_t at, const char* name11, std::uint8_t attr,
               std::uint32_t cluster, std::uint32_t size) {
  std::memcpy(b.data() + at, name11, 11);
  b[at + 11] = attr;
  put16(b, at + 16, 0x5A21);
  put16(b, at + 18, 0x5A21);
  put16(b, at + 24, 0x5A21);
  put16(b, at + 26, cluster);
  put32(b, at + 28, size);
}

}  // namespace

fs::path default_efi_path(const fs::path& build_dir) {
  const std::string override_path = env("T81_TERNARYOS_EFI");
  if (!override_path.empty()) return override_path;
  return build_dir / "ternaryos" / "qemu_slice6" / "BOOTAA64.EFI";
}

bool resolve_guest_config(GuestConfig& cfg, Failure& err) {
  if (!exists_file(cfg.efi)) {
    return fail(err, "ERR_EFI_NOT_FOUND",
                "EFI image not found at " + cfg.efi.string() +
                    "; build t81_ternaryos_qemu_slice6_efi or pass --efi");
  }
  if (cfg.qemu.empty()) cfg.qemu = env("T81_QEMU_BIN");
  if (cfg.qemu.empty()) cfg.qemu = find_on_path("qemu-system-aarch64");
  if (!exists_file(cfg.qemu)) {
    return fail(err, "ERR_QEMU_NOT_FOUND", "qemu-system-aarch64 was not found");
  }
  std::error_code ec;
  const fs::path qemu_real = fs::weakly_canonical(cfg.qemu, ec);
  const fs::path share = qemu_real.parent_path().parent_path() / "share" / "qemu";
  if (cfg.firmware.empty()) cfg.firmware = env("T81_EDK2_CODE");
  if (cfg.firmware.empty()) {
    cfg.firmware = first_existing({"/usr/share/AAVMF/AAVMF_CODE.fd", share / "edk2-aarch64-code.fd",
                                   "/usr/share/qemu/edk2-aarch64-code.fd",
                                   "/opt/homebrew/share/qemu/edk2-aarch64-code.fd",
                                   "/usr/local/share/qemu/edk2-aarch64-code.fd"});
  }
  if (!exists_file(cfg.firmware)) {
    return fail(err, "ERR_FIRMWARE_NOT_FOUND", "AArch64 EDK2 firmware was not found");
  }
  if (cfg.firmware_vars.empty()) cfg.firmware_vars = env("T81_EDK2_VARS");
  if (cfg.firmware_vars.empty()) {
    const fs::path dir = cfg.firmware.parent_path();
    cfg.firmware_vars = first_existing({dir / "AAVMF_VARS.fd", dir / "edk2-arm-vars.fd"});
  }
  if (!exists_file(cfg.firmware_vars)) {
    return fail(err, "ERR_FIRMWARE_NOT_FOUND", "EDK2 variable store was not found");
  }
  return true;
}

bool build_boot_image(const Bytes& efi, Bytes& image, Failure& err) {
  if (efi.size() < 64 || efi[0] != 'M' || efi[1] != 'Z') {
    return fail(err, "ERR_EFI_INVALID", "EFI image is not a PE binary");
  }
  if (efi.size() > (6u << 20)) return fail(err, "ERR_EFI_INVALID", "EFI image exceeds 6 MiB");

  // 8 MiB MBR disk with one FAT16 partition holding /EFI/BOOT/BOOTAA64.EFI.
  constexpr std::uint32_t kTotal = 16384, kStart = 2048, kPart = kTotal - kStart;
  constexpr std::uint32_t kSpc = 2, kReserved = 1, kRootEntries = 512, kFatSectors = 32;
  constexpr std::size_t kBase = kStart * 512;
  image.assign(kTotal * 512, 0);
  image[446 + 4] = 0xEF;
  put32(image, 446 + 8, kStart);
  put32(image, 446 + 12, kPart);
  image[510] = 0x55;
  image[511] = 0xAA;

  image[kBase] = 0xEB;
  image[kBase + 1] = 0x3C;
  image[kBase + 2] = 0x90;
  std::memcpy(image.data() + kBase + 3, "T81     ", 8);
  put16(image, kBase + 11, 512);
  image[kBase + 13] = kSpc;
  put16(image, kBase + 14, kReserved);
  image[kBase + 16] = 2;
  put16(image, kBase + 17, kRootEntries);
  put16(image, kBase + 19, kPart);
  image[kBase + 21] = 0xF8;
  put16(image, kBase + 22, kFatSectors);
  put16(image, kBase + 24, 32);
  put16(image, kBase + 26, 64);
  put32(image, kBase + 28, kStart);
  image[kBase + 36] = 0x80;
  image[kBase + 38] = 0x29;
  put32(image, kBase + 39, 0x54383100);
  std::memcpy(image.data() + kBase + 43, "T81BOOT    ", 11);
  std::memcpy(image.data() + kBase + 54, "FAT16   ", 8);
  image[kBase + 510] = 0x55;
  image[kBase + 511] = 0xAA;

  const std::size_t fat = kBase + kReserved * 512;
  const std::size_t root = fat + 2 * kFatSectors * 512;
  const std::size_t data = root + kRootEntries * 32;
  constexpr std::size_t kCluster = kSpc * 512;
  auto cluster_at = [&](std::uint32_t c) { return data + (c - 2) * kCluster; };
  auto set_fat = [&](std::uint32_t c, std::uint32_t v) {
    put16(image, fat + c * 2, v);
    put16(image, fat + kFatSectors * 512 + c * 2, v);
  };
  set_fat(0, 0xFFF8);
  set_fat(1, 0xFFFF);
  set_fat(2, 0xFFFF);
  set_fat(3, 0xFFFF);
  set_fat(4, 0xFFFF);
  dir_entry(image, root, "EFI        ", 0x10, 2, 0);
  // The EFI stub writes its boot report into /TERNOS.
  dir_entry(image, root + 32, "TERNOS     ", 0x10, 4, 0);
  dir_entry(image, cluster_at(4), ".          ", 0x10, 4, 0);
  dir_entry(image, cluster_at(4) + 32, "..         ", 0x10, 0, 0);
  const std::size_t efi_dir = cluster_at(2);
  dir_entry(image, efi_dir, ".          ", 0x10, 2, 0);
  dir_entry(image, efi_dir + 32, "..         ", 0x10, 0, 0);
  dir_entry(image, efi_dir + 64, "BOOT       ", 0x10, 3, 0);
  const std::size_t boot_dir = cluster_at(3);
  dir_entry(image, boot_dir, ".          ", 0x10, 3, 0);
  dir_entry(image, boot_dir + 32, "..         ", 0x10, 2, 0);
  dir_entry(image, boot_dir + 64, "BOOTAA64EFI", 0x20, 5, static_cast<std::uint32_t>(efi.size()));
  const auto clusters = static_cast<std::uint32_t>((efi.size() + kCluster - 1) / kCluster);
  for (std::uint32_t i = 0; i < clusters; ++i) {
    set_fat(5 + i, i + 1 == clusters ? 0xFFFF : 6 + i);
  }
  std::memcpy(image.data() + cluster_at(5), efi.data(), efi.size());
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
    for (std::size_t k = 0; k < p.code.size(); ++k) {
      subset::encode_insn(p.code[k], code + k * subset::kInsnBytes);
    }
    std::uint8_t* e = dir + subset::kEntriesOffset + i * subset::kEntryBytes;
    std::memcpy(e, p.name.data(), p.name.size());
    subset::write_le(e + 24, lba, 4);
    subset::write_le(e + 28, p.code.size(), 4);
    std::uint64_t sum =
        subset::fnv1a(code, static_cast<std::uint32_t>(p.code.size()) * subset::kInsnBytes);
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

std::vector<std::string> qemu_argv(const GuestConfig& cfg, const std::string& vars,
                                   const std::string& boot, const std::string& store) {
  return {cfg.qemu.empty() ? "qemu-system-aarch64" : cfg.qemu.string(),
          "-nodefaults",
          "-machine",
          "virt,gic-version=3",
          "-cpu",
          "cortex-a57",
          "-smp",
          "1",
          "-m",
          "512M",
          "-nographic",
          "-monitor",
          "none",
          "-serial",
          "stdio",
          "-no-reboot",
          "-global",
          "virtio-mmio.force-legacy=off",
          "-drive",
          "if=pflash,format=raw,readonly=on,file=" +
              (cfg.firmware.empty() ? std::string("<edk2-code>") : qemu_escape(cfg.firmware)),
          "-drive",
          "if=pflash,format=raw,file=" + vars,
          "-drive",
          "id=boot0,if=none,format=raw,file=" + boot,
          "-device",
          "virtio-blk-device,drive=boot0,bootindex=0",
          "-drive",
          "id=canon0,if=none,format=raw,file=" + store,
          "-device",
          "virtio-blk-device,drive=canon0,bootindex=1"};
}

namespace {

std::string kv(const std::string& line, const std::string& key) {
  const std::string needle = " " + key + "=";
  const auto at = line.find(needle);
  if (at == std::string::npos) return {};
  const auto start = at + needle.size();
  const auto end = line.find(' ', start);
  return line.substr(start, end == std::string::npos ? std::string::npos : end - start);
}

// Sets the EDK2 boot Timeout variable to zero in a private copy of the variable store.
void skip_firmware_wait(Bytes& vars) {
  static const std::uint8_t kAuth[16] = {0x78, 0x2c, 0xf3, 0xaa, 0x7b, 0x94, 0x9a, 0x43,
                                         0xa1, 0x80, 0x2e, 0x14, 0x4e, 0xc3, 0x77, 0x92};
  static const std::uint8_t kPlain[16] = {0x16, 0x36, 0xcf, 0xdd, 0x75, 0x32, 0x64, 0x41,
                                          0x98, 0xb6, 0xfe, 0x85, 0x70, 0x7f, 0xfe, 0x7d};
  static const std::uint8_t kGlobal[16] = {0x61, 0xdf, 0xe4, 0x8b, 0xca, 0x93, 0xd2, 0x11,
                                           0xaa, 0x0d, 0x00, 0xe0, 0x98, 0x03, 0x2b, 0x8c};
  if (vars.size() < 4096 || std::memcmp(vars.data() + 0x28, "_FVH", 4) != 0) return;
  const std::size_t fv = static_cast<std::size_t>(subset::read_le(vars.data() + 0x30, 2));
  if (fv < 0x38 || fv + 28 > vars.size()) return;
  const std::uint8_t* store = vars.data() + fv;
  std::size_t header = 0, names = 0;
  if (std::memcmp(store, kAuth, 16) == 0) {
    header = 60;
    names = 36;
  } else if (std::memcmp(store, kPlain, 16) == 0) {
    header = 32;
    names = 8;
  } else {
    return;
  }
  const std::size_t size = static_cast<std::size_t>(subset::read_le(store + 16, 4));
  if (store[20] != 0x5a || store[21] != 0xfe || size > vars.size() - fv) return;
  const std::size_t end = fv + size;
  Bytes name;
  for (char c : std::string_view("Timeout")) {
    name.push_back(static_cast<std::uint8_t>(c));
    name.push_back(0);
  }
  name.push_back(0);
  name.push_back(0);
  std::size_t off = fv + 28;
  while (off + header <= end && vars[off] == 0xaa && vars[off + 1] == 0x55) {
    std::uint8_t* v = vars.data() + off;
    const auto ns = static_cast<std::size_t>(subset::read_le(v + names, 4));
    const auto ds = static_cast<std::size_t>(subset::read_le(v + names + 4, 4));
    if (ns > end - off - header || ds > end - off - header - ns) return;
    if (v[2] == 0x3f && ns == name.size() && ds == 2 &&
        std::memcmp(v + names + 8, kGlobal, 16) == 0 &&
        std::memcmp(v + header, name.data(), ns) == 0) {
      v[header + ns] = 0;
      v[header + ns + 1] = 0;
      return;
    }
    off = (off + header + ns + ds + 3) & ~std::size_t{3};
  }
  const std::size_t need = header + name.size() + 2;
  if (off + need > end) return;
  std::uint8_t* v = vars.data() + off;
  if (!std::all_of(v, v + need, [](std::uint8_t b) { return b == 0xff; })) return;
  std::memset(v, 0, need);
  v[0] = 0xaa;
  v[1] = 0x55;
  v[2] = 0x3f;
  subset::write_le(v + 4, 7, 4);
  subset::write_le(v + names, name.size(), 4);
  subset::write_le(v + names + 4, 2, 4);
  std::memcpy(v + names + 8, kGlobal, 16);
  std::memcpy(v + header, name.data(), name.size());
}

}  // namespace

bool run_guest(const GuestConfig& cfg, const Bytes& store, GuestRun& out, Failure& err) {
  out = GuestRun{};
  Bytes efi, image;
  if (!read_any(cfg.efi, efi)) return fail(err, "ERR_EFI_NOT_FOUND", "could not read EFI image");
  if (!build_boot_image(efi, image, err)) return false;
  out.efi_digest = sha_hex(efi);
  out.store_digest = sha_hex(store);
  try {
    TempDir dir;
    const fs::path boot = dir.path() / "boot.img";
    const fs::path canon = dir.path() / "store.img";
    const fs::path vars = dir.path() / "vars.fd";
    Bytes nv;
    if (!read_any(cfg.firmware_vars, nv, 128ull << 20)) {
      return fail(err, "ERR_GUEST_SETUP", "could not read EDK2 variables");
    }
    skip_firmware_wait(nv);
    if (!write_any(vars, nv)) return fail(err, "ERR_GUEST_SETUP", "could not copy EDK2 variables");
    if (!write_any(boot, image) || !write_any(canon, store)) {
      return fail(err, "ERR_GUEST_SETUP", "could not write guest images");
    }
    const auto res = run_process_capture(
        qemu_argv(cfg, qemu_escape(vars), qemu_escape(boot), qemu_escape(canon)), std::nullopt, {},
        cfg.timeout_s * 1000);
    if (!res.error_message.empty()) return fail(err, "ERR_QEMU", res.error_message);
    out.exit_code = res.exit_code;
    out.timed_out = res.timed_out;
    out.log = res.stdout_text + res.stderr_text;
  } catch (const std::exception& e) {
    return fail(err, "ERR_GUEST_SETUP", e.what());
  }

  std::vector<std::string> printed;
  bool in_cmd = false;
  for (const auto& raw : split_lines(out.log)) {
    const std::string line = trim(raw);
    if (!out.booted && line.starts_with("[axion] programs: ")) {
      out.booted = true;
      out.policy_digest = kv(line, "policy");
    }
    if (!in_cmd && line == "[t8sg done]") out.script_done = true;
    if (line == "[axion] power off") out.powered_off = true;
    if (line.starts_with("[t8sg begin ")) {
      out.outputs.emplace_back();
      in_cmd = true;
      printed.clear();
      continue;
    }
    if (line.starts_with("[t8sg end ")) {
      in_cmd = false;
      continue;
    }
    if (in_cmd) out.outputs.back() += raw + "\n";
    if (line.starts_with("out ")) printed.push_back(line.substr(4));
    if (line.starts_with("outx ")) {
      Bytes b;
      const std::string hex = line.substr(5);
      if (hex == "-" || mcp_detail::decode_hex_bytes(hex, b)) printed.push_back(to_text(b));
    }
    if (line.starts_with("tisc result ")) {
      Execution e;
      e.status = kv(line, "status");
      e.ok = e.status == "None";
      parse_u64(kv(line, "steps"), e.steps);
      const std::string r2 = kv(line, "r2");
      std::from_chars(r2.data(), r2.data() + r2.size(), e.r2);
      e.output = std::move(printed);
      printed.clear();
      out.results.push_back(std::move(e));
      out.result_names.push_back(kv(line, "name"));
      out.result_digests.push_back(kv(line, "digest"));
      out.result_commands.push_back(out.outputs.empty() ? 0 : out.outputs.size() - 1);
    }
  }
  if (out.timed_out) {
    return fail(err, "ERR_GUEST_TIMEOUT",
                "guest did not finish within " + std::to_string(cfg.timeout_s) + "s");
  }
  if (!out.booted) {
    return fail(err, "ERR_GUEST_BOOT",
                "guest did not load the program store (QEMU exit " + std::to_string(out.exit_code) +
                    "); rebuild the EFI image");
  }
  if (!out.powered_off || out.exit_code != 0) {
    return fail(err, "ERR_GUEST_SHUTDOWN", "guest did not power off cleanly");
  }
  return true;
}

std::string guest_command_status(const std::string& output) {
  static const std::vector<std::string> kHeads = {"cat", "cd",     "compile", "exit",    "hash",
                                                  "ls",  "policy", "run",     "service", "tier"};
  for (const auto& raw : split_lines(output)) {
    const std::string line = trim(raw);
    if (line.find("ShellExec: Deny") != std::string::npos) return "unknown_command";
    if (line.starts_with("error ") || line.starts_with("error:")) return "error";
    if (line.starts_with("unavailable")) return "unavailable";
    if (line.starts_with("[axion studio]") || line.starts_with("[axion agent]")) {
      return "handoff_only";
    }
    std::istringstream in(line);
    std::string head, word;
    in >> head >> word;
    if (std::find(kHeads.begin(), kHeads.end(), head) == kHeads.end()) continue;
    if (head == "service" && (word == "show" || word == "start")) in >> word;
    if (!word.empty() && word.back() == ':') word.pop_back();
    for (const char* bad : {"missing", "invalid", "failed", "denied", "unavailable"}) {
      if (word == bad) return bad;
    }
  }
  return "ok";
}

// ── Receipts ─────────────────────────────────────────────────────────────────

namespace {
// Sorted keys and no whitespace, so a re-serialized receipt still verifies.
std::string canonical_json(const JsonNode& n) {
  switch (n.kind) {
    case JsonNode::Kind::String:
      return q(n.str);
    case JsonNode::Kind::Array: {
      std::vector<std::string> items;
      for (const auto& item : n.arr) items.push_back(canonical_json(item));
      return json_array(items);
    }
    case JsonNode::Kind::Object: {
      std::vector<std::string> keys;
      for (const auto& kv : n.obj) keys.push_back(kv.first);
      std::sort(keys.begin(), keys.end());
      Obj o;
      for (const auto& k : keys) o.raw(k, canonical_json(n.obj.at(k)));
      return o.done();
    }
    default:
      return n.str;
  }
}
}  // namespace

std::string make_receipt(const std::string& kind, const std::string& body_json) {
  JsonNode body;
  const std::string canonical = parse_json(body_json, body) ? canonical_json(body) : body_json;
  const std::string digest = sha_hex(kind + "\n" + canonical);
  return Obj()
      .str("schema", "t81.ternaryos-receipt.v1")
      .str("kind", kind)
      .str("signature", "unsigned")
      .raw("body", body_json)
      .str("receipt_sha3_512", "sha3-512:" + digest)
      .done();
}

bool verify_receipt(const std::string& text, Failure& err) {
  JsonNode node;
  if (!parse_json(text, node) ||
      mcp_detail::arg_str(node, "schema") != "t81.ternaryos-receipt.v1") {
    return fail(err, "ERR_RECEIPT_INVALID", "not a t81.ternaryos-receipt.v1 document");
  }
  const JsonNode* body = field(node, "body");
  if (body == nullptr || body->kind != JsonNode::Kind::Object) {
    return fail(err, "ERR_RECEIPT_INVALID", "receipt has no body");
  }
  const std::string expect =
      "sha3-512:" + sha_hex(mcp_detail::arg_str(node, "kind") + "\n" + canonical_json(*body));
  if (mcp_detail::arg_str(node, "receipt_sha3_512") != expect) {
    return fail(err, "ERR_RECEIPT_MISMATCH", "receipt digest does not match its body");
  }
  return true;
}

std::string failure_json(const std::string& schema, const Failure& err) {
  Obj o;
  o.str("schema", schema).flag("ok", false).str("code", err.code).str("error", err.message);
  if (!err.rule.empty()) o.str("rule", err.rule);
  return o.done();
}

}  // namespace t81::cli::ternos
