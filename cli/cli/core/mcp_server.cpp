#include "cli/cli/core/mcp_server.hpp"

#include "cli/cli/core/cmd_receipt.hpp"

#include "crypto/ed25519_bundle.hpp"
#include "provider/provider_governor.hpp"
#include "t81/axion/ai_hooks.hpp"
#include "t81/axion/policy.hpp"
#include "t81/axion/policy_engine.hpp"
#include "t81/canonfs/canon_driver.hpp"
#include "t81/config.hpp"
#include "t81/crypto/sha3.hpp"
#include "t81/isa/binary_io.hpp"
#include "t81/isa/encoding.hpp"
#include "t81/isa/opcodes.hpp"
#include "t81/vm/vm.hpp"
#include "runtime/vm/internal/tensor_helpers.hpp"

#include <algorithm>
#include <atomic>
#include <bit>
#include <cctype>
#include <cerrno>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <numeric>
#include <optional>
#include <sstream>
#include <string_view>
#include <unordered_map>
#include <unordered_set>

namespace t81::cli {

namespace {

namespace fs = std::filesystem;

struct TxEntry {
  fs::path target_path;
  fs::path backup_path;
  fs::path staging_path;
  std::string before_sha3_512;
};

struct ActiveTx {
  std::string tx_id;
  std::string agent_id;
  fs::path target_path;
  fs::path backup_path;
  fs::path staging_path;
  std::string before_sha3_512;
  bool isolated = false;
  bool is_group = false;
  std::vector<TxEntry> entries;
};

std::string json_escape_mcp(std::string_view input) {
  static constexpr char kHex[] = "0123456789abcdef";
  std::string out;
  out.reserve(input.size() + 8);
  for (char ch : input) {
    const auto uc = static_cast<unsigned char>(ch);
    switch (ch) {
      case '"':
        out += "\\\"";
        break;
      case '\\':
        out += "\\\\";
        break;
      case '\b':
        out += "\\b";
        break;
      case '\f':
        out += "\\f";
        break;
      case '\n':
        out += "\\n";
        break;
      case '\r':
        out += "\\r";
        break;
      case '\t':
        out += "\\t";
        break;
      default:
        if (uc < 0x20U) {
          out += "\\u00";
          out.push_back(kHex[(uc >> 4U) & 0x0FU]);
          out.push_back(kHex[uc & 0x0FU]);
        } else {
          out.push_back(ch);
        }
        break;
    }
  }
  return out;
}

void append_utf8_codepoint(std::string& out, uint32_t cp) {
  if (cp <= 0x7FU) {
    out.push_back(static_cast<char>(cp));
  } else if (cp <= 0x7FFU) {
    out.push_back(static_cast<char>(0xC0U | ((cp >> 6U) & 0x1FU)));
    out.push_back(static_cast<char>(0x80U | (cp & 0x3FU)));
  } else if (cp <= 0xFFFFU) {
    out.push_back(static_cast<char>(0xE0U | ((cp >> 12U) & 0x0FU)));
    out.push_back(static_cast<char>(0x80U | ((cp >> 6U) & 0x3FU)));
    out.push_back(static_cast<char>(0x80U | (cp & 0x3FU)));
  } else if (cp <= 0x10FFFFU) {
    out.push_back(static_cast<char>(0xF0U | ((cp >> 18U) & 0x07U)));
    out.push_back(static_cast<char>(0x80U | ((cp >> 12U) & 0x3FU)));
    out.push_back(static_cast<char>(0x80U | ((cp >> 6U) & 0x3FU)));
    out.push_back(static_cast<char>(0x80U | (cp & 0x3FU)));
  }
}

struct JsonNode {
  enum class Kind { Null, Bool, Number, String, Array, Object } kind = Kind::Null;
  std::string str;  // decoded string for String; raw token for Number/Bool/Null
  std::string raw;  // exact raw JSON slice (useful for preserving JSON-RPC id)
  std::unordered_map<std::string, JsonNode> obj;
  std::vector<JsonNode> arr;
};

class ScopedJsonParser {
public:
  explicit ScopedJsonParser(std::string_view src) : s_(src) {}

  bool parse(JsonNode& out) {
    skip_ws();
    if (!parse_val(out)) return false;
    skip_ws();
    return i_ == s_.size();
  }

private:
  void skip_ws() {
    while (i_ < s_.size() &&
           (s_[i_] == ' ' || s_[i_] == '\t' || s_[i_] == '\r' || s_[i_] == '\n')) {
      ++i_;
    }
  }

  bool parse_hex4(uint16_t& out) {
    if (i_ + 4 > s_.size()) return false;
    uint16_t val = 0;
    for (int k = 0; k < 4; ++k) {
      const char h = s_[i_++];
      val <<= 4U;
      if (h >= '0' && h <= '9') {
        val |= static_cast<uint16_t>(h - '0');
      } else if (h >= 'a' && h <= 'f') {
        val |= static_cast<uint16_t>(10 + (h - 'a'));
      } else if (h >= 'A' && h <= 'F') {
        val |= static_cast<uint16_t>(10 + (h - 'A'));
      } else {
        return false;
      }
    }
    out = val;
    return true;
  }

  bool parse_string(std::string& decoded, std::string& raw) {
    if (i_ >= s_.size() || s_[i_] != '"') return false;
    const size_t start = i_++;
    decoded.clear();
    while (i_ < s_.size()) {
      const char c = s_[i_++];
      if (static_cast<unsigned char>(c) < 0x20U) return false;
      if (c == '"') {
        raw.assign(s_.substr(start, i_ - start));
        return true;
      }
      if (c == '\\') {
        if (i_ >= s_.size()) return false;
        const char e = s_[i_++];
        switch (e) {
          case '"':
            decoded.push_back('"');
            break;
          case '\\':
            decoded.push_back('\\');
            break;
          case '/':
            decoded.push_back('/');
            break;
          case 'b':
            decoded.push_back('\b');
            break;
          case 'f':
            decoded.push_back('\f');
            break;
          case 'n':
            decoded.push_back('\n');
            break;
          case 'r':
            decoded.push_back('\r');
            break;
          case 't':
            decoded.push_back('\t');
            break;
          case 'u': {
            uint16_t u1 = 0;
            if (!parse_hex4(u1)) return false;
            uint32_t cp = u1;
            if (u1 >= 0xD800U && u1 <= 0xDBFFU) {
              if (i_ + 2 > s_.size() || s_[i_] != '\\' || s_[i_ + 1] != 'u') return false;
              i_ += 2;
              uint16_t u2 = 0;
              if (!parse_hex4(u2) || u2 < 0xDC00U || u2 > 0xDFFFU) return false;
              cp = 0x10000U + ((static_cast<uint32_t>(u1 - 0xD800U) << 10U) |
                               static_cast<uint32_t>(u2 - 0xDC00U));
            } else if (u1 >= 0xDC00U && u1 <= 0xDFFFU) {
              return false;
            }
            append_utf8_codepoint(decoded, cp);
            break;
          }
          default:
            return false;
        }
      } else {
        decoded.push_back(c);
      }
    }
    return false;
  }

  bool parse_val(JsonNode& out, int depth = 0) {
    static constexpr int kMaxDepth = 64;
    if (depth > kMaxDepth) return false;
    skip_ws();
    if (i_ >= s_.size()) return false;
    const char c = s_[i_];
    if (c == '"') {
      out.kind = JsonNode::Kind::String;
      return parse_string(out.str, out.raw);
    }
    if (c == '{') {
      out.kind = JsonNode::Kind::Object;
      const size_t start = i_++;
      skip_ws();
      if (i_ < s_.size() && s_[i_] == '}') {
        ++i_;
        out.raw.assign(s_.substr(start, i_ - start));
        return true;
      }
      while (true) {
        skip_ws();
        std::string k, kraw;
        if (!parse_string(k, kraw)) return false;
        if (out.obj.contains(k)) return false;
        skip_ws();
        if (i_ >= s_.size() || s_[i_] != ':') return false;
        ++i_;
        JsonNode val;
        if (!parse_val(val, depth + 1)) return false;
        out.obj.emplace(std::move(k), std::move(val));
        skip_ws();
        if (i_ < s_.size() && s_[i_] == ',') {
          ++i_;
          continue;
        }
        if (i_ < s_.size() && s_[i_] == '}') {
          ++i_;
          out.raw.assign(s_.substr(start, i_ - start));
          return true;
        }
        return false;
      }
    }
    if (c == '[') {
      out.kind = JsonNode::Kind::Array;
      const size_t start = i_++;
      skip_ws();
      if (i_ < s_.size() && s_[i_] == ']') {
        ++i_;
        out.raw.assign(s_.substr(start, i_ - start));
        return true;
      }
      while (true) {
        JsonNode elem;
        if (!parse_val(elem, depth + 1)) return false;
        out.arr.push_back(std::move(elem));
        skip_ws();
        if (i_ < s_.size() && s_[i_] == ',') {
          ++i_;
          continue;
        }
        if (i_ < s_.size() && s_[i_] == ']') {
          ++i_;
          out.raw.assign(s_.substr(start, i_ - start));
          return true;
        }
        return false;
      }
    }
    const size_t start = i_;
    while (i_ < s_.size() && s_[i_] != ',' && s_[i_] != '}' && s_[i_] != ']' && s_[i_] != ' ' &&
           s_[i_] != '\t' && s_[i_] != '\r' && s_[i_] != '\n') {
      ++i_;
    }
    if (i_ == start) return false;
    out.raw.assign(s_.substr(start, i_ - start));
    out.str = out.raw;
    if (out.raw == "null") {
      out.kind = JsonNode::Kind::Null;
    } else if (out.raw == "true" || out.raw == "false") {
      out.kind = JsonNode::Kind::Bool;
    } else {
      out.kind = JsonNode::Kind::Number;
    }
    return true;
  }

  std::string_view s_;
  size_t i_ = 0;
};

std::string arg_str(const JsonNode& obj, const std::string& key) {
  if (obj.kind != JsonNode::Kind::Object) return {};
  auto it = obj.obj.find(key);
  if (it == obj.obj.end() || it->second.kind != JsonNode::Kind::String) return {};
  return it->second.str;
}

bool arg_bool(const JsonNode& obj, const std::string& key, bool default_val = false) {
  if (obj.kind != JsonNode::Kind::Object) return default_val;
  auto it = obj.obj.find(key);
  if (it == obj.obj.end() || it->second.kind != JsonNode::Kind::Bool) return default_val;
  return it->second.str == "true";
}

bool arg_int64_strict(const JsonNode& obj, const std::string& key, int64_t& out,
                      int64_t default_val = 0) {
  out = default_val;
  if (obj.kind != JsonNode::Kind::Object) return true;
  auto it = obj.obj.find(key);
  if (it == obj.obj.end()) return true;
  if (it->second.kind != JsonNode::Kind::Number) return false;
  try {
    std::size_t pos = 0;
    const long long parsed = std::stoll(it->second.raw, &pos, 10);
    if (pos != it->second.raw.size()) return false;
    out = static_cast<int64_t>(parsed);
    return true;
  } catch (...) {
    return false;
  }
}

bool env_compact_mode() {
  const char* v = std::getenv("T81_MCP_COMPACT");
  return v != nullptr && (std::strcmp(v, "1") == 0 || std::strcmp(v, "true") == 0);
}

const char* trap_name_str(t81::vm::Trap t) {
  using t81::vm::Trap;
  switch (t) {
    case Trap::None:
      return "None";
    case Trap::DecodeFault:
      return "DecodeFault";
    case Trap::TypeFault:
      return "TypeFault";
    case Trap::BoundsFault:
      return "BoundsFault";
    case Trap::StackFault:
      return "StackFault";
    case Trap::DivisionFault:
      return "DivisionFault";
    case Trap::SecurityFault:
      return "SecurityFault";
    case Trap::TierFault:
      return "TierFault";
    case Trap::ShapeFault:
      return "ShapeFault";
    case Trap::TrapInstruction:
      return "TrapInstruction";
    case Trap::Unimplemented:
      return "Unimplemented";
    case Trap::AssertionFailed:
      return "AssertionFailed";
    case Trap::EthicsViolation:
      return "EthicsViolation";
    case Trap::CapabilityDenied:
      return "CapabilityDenied";
    case Trap::ActivationFault:
      return "ActivationFault";
    case Trap::FFIPolicyDenied:
      return "FFIPolicyDenied";
    default:
      return "UnknownTrap";
  }
}

bool arg_double(const JsonNode& obj, const std::string& key, double default_val, double& out) {
  out = default_val;
  if (obj.kind != JsonNode::Kind::Object) return true;
  auto it = obj.obj.find(key);
  if (it == obj.obj.end() || it->second.kind == JsonNode::Kind::Null) return true;
  if (it->second.kind != JsonNode::Kind::Number && it->second.kind != JsonNode::Kind::String) {
    return false;
  }
  const std::string& s = it->second.str;
  if (s.empty() || std::isspace(static_cast<unsigned char>(s.front()))) return false;
  errno = 0;
  char* endp = nullptr;
  const double v = std::strtod(s.c_str(), &endp);
  if (errno == ERANGE || endp == s.c_str() || *endp != '\0') return false;
  out = v;
  return true;
}

bool arg_u64(const JsonNode& obj, const std::string& key, uint64_t default_val, uint64_t& out) {
  out = default_val;
  if (obj.kind != JsonNode::Kind::Object) return true;
  auto it = obj.obj.find(key);
  if (it == obj.obj.end() || it->second.kind == JsonNode::Kind::Null) return true;
  if (it->second.kind != JsonNode::Kind::Number && it->second.kind != JsonNode::Kind::String) {
    return false;
  }
  const std::string& s = it->second.str;
  if (s.empty() || !std::isdigit(static_cast<unsigned char>(s.front()))) return false;
  errno = 0;
  char* endp = nullptr;
  const unsigned long long v = std::strtoull(s.c_str(), &endp, 10);
  if (errno == ERANGE || endp == s.c_str() || *endp != '\0') return false;
  out = static_cast<uint64_t>(v);
  return true;
}

struct PathJail {
  std::vector<fs::path> roots;
  mutable std::string last_error;
  static constexpr std::uintmax_t kMaxReadBytes = 64ull * 1024ull * 1024ull;

  bool within(const fs::path& canonical) const {
    const fs::path canon = canonical.lexically_normal();
    for (const auto& root : roots) {
      if (canon == root) return true;
      const fs::path rel = canon.lexically_relative(root);
      if (rel.empty() || rel.is_absolute()) continue;
      bool escapes = false;
      for (const auto& part : rel) {
        if (part == "..") {
          escapes = true;
          break;
        }
      }
      if (!escapes) return true;
    }
    return false;
  }

  // Relative paths resolve under the first root. Absolute paths must land inside any root
  // after symlink and ".." canonicalization.
  bool resolve(const fs::path& input, fs::path& canonical) const {
    last_error.clear();
    if (input.empty()) {
      last_error = "empty path";
      return false;
    }
    const auto native = input.native();
    if (std::find(native.begin(), native.end(), fs::path::value_type{}) != native.end()) {
      last_error = "could not resolve path";
      return false;
    }
    std::error_code ec;
    fs::path abs = input;
    if (abs.is_relative()) {
      if (roots.empty()) {
        last_error = "MCP filesystem root is not configured";
        return false;
      }
      abs = roots.front() / abs;
    }
    const fs::path canon = fs::weakly_canonical(abs, ec);
    if (ec) {
      last_error = "could not resolve path";
      return false;
    }
    if (!within(canon)) {
      last_error = "path is outside the MCP filesystem root";
      return false;
    }
    canonical = canon;
    return true;
  }

  bool resolve(const std::string& input, fs::path& canonical) const {
    if (input.find('\0') != std::string::npos) {
      last_error = "could not resolve path";
      return false;
    }
    return resolve(fs::path(input), canonical);
  }

  std::string relative_posix(const fs::path& canonical) const {
    const fs::path canon = canonical.lexically_normal();
    for (const auto& root : roots) {
      if (canon == root) return ".";
      const fs::path rel = canon.lexically_relative(root);
      if (rel.empty() || rel.is_absolute()) continue;
      bool escapes = false;
      for (const auto& part : rel) {
        if (part == "..") {
          escapes = true;
          break;
        }
      }
      if (!escapes) return rel.generic_string();
    }
    return canon.generic_string();
  }
};

bool write_file_bytes_atomic(const PathJail& jail, const fs::path& path,
                             const std::vector<uint8_t>& data) {
  fs::path canonical;
  if (!jail.resolve(path, canonical)) return false;
  fs::path tmp = canonical;
  tmp += ".tmp.t81";
  std::ofstream ofs(tmp, std::ios::binary | std::ios::trunc);
  if (!ofs) {
    jail.last_error = "could not write file";
    return false;
  }
  if (!data.empty()) {
    ofs.write(reinterpret_cast<const char*>(data.data()),
              static_cast<std::streamsize>(data.size()));
  }
  ofs.flush();
  const bool ok = static_cast<bool>(ofs);
  ofs.close();
  if (!ok) {
    std::error_code ec;
    fs::remove(tmp, ec);
    jail.last_error = "could not write file";
    return false;
  }
  std::error_code ec;
  fs::rename(tmp, canonical, ec);
  if (ec) {
    fs::remove(tmp, ec);
    jail.last_error = "could not write file";
    return false;
  }
  return true;
}

std::string sha3_512_hex(const std::vector<uint8_t>& bytes) {
  const auto digest = t81::crypto::sha3_512(bytes);
  static const char* kHex = "0123456789abcdef";
  std::string hex;
  hex.reserve(digest.size() * 2);
  for (uint8_t b : digest) {
    hex.push_back(kHex[(b >> 4) & 0xF]);
    hex.push_back(kHex[b & 0xF]);
  }
  return "sha3-512:" + hex;
}

bool read_file_bytes(const PathJail& jail, const fs::path& path, std::vector<uint8_t>& out) {
  fs::path canonical;
  if (!jail.resolve(path, canonical)) return false;
  std::ifstream ifs(canonical, std::ios::binary);
  if (!ifs) {
    jail.last_error = "could not open file";
    return false;
  }
  out.clear();
  char buf[8192];
  while (ifs) {
    ifs.read(buf, sizeof(buf));
    const auto n = static_cast<std::size_t>(ifs.gcount());
    if (n == 0) break;
    if (out.size() + n > PathJail::kMaxReadBytes) {
      out.clear();
      jail.last_error = "file exceeds MCP read limit";
      return false;
    }
    out.insert(out.end(), buf, buf + n);
  }
  if (ifs.bad()) {
    out.clear();
    jail.last_error = "could not open file";
    return false;
  }
  return true;
}

bool write_file_bytes(const PathJail& jail, const fs::path& path,
                      const std::vector<uint8_t>& data) {
  fs::path canonical;
  if (!jail.resolve(path, canonical)) return false;
  std::ofstream ofs(canonical, std::ios::binary | std::ios::trunc);
  if (!ofs) {
    jail.last_error = "could not write file";
    return false;
  }
  if (!data.empty()) {
    ofs.write(reinterpret_cast<const char*>(data.data()),
              static_cast<std::streamsize>(data.size()));
  }
  if (!ofs.good()) {
    jail.last_error = "could not write file";
    return false;
  }
  return true;
}

bool path_text_has_nul(const std::string& path) { return path.find('\0') != std::string::npos; }

bool read_file_bytes(const PathJail& jail, const std::string& path, std::vector<uint8_t>& out) {
  if (path_text_has_nul(path)) {
    jail.last_error = "could not resolve path";
    return false;
  }
  return read_file_bytes(jail, fs::path(path), out);
}

bool write_file_bytes_atomic(const PathJail& jail, const std::string& path,
                             const std::vector<uint8_t>& data) {
  if (path_text_has_nul(path)) {
    jail.last_error = "could not resolve path";
    return false;
  }
  return write_file_bytes_atomic(jail, fs::path(path), data);
}

std::string io_failure_json(const PathJail& jail, std::string_view fallback) {
  const std::string& err = jail.last_error.empty() ? std::string(fallback) : jail.last_error;
  return "{\"ok\":false,\"error\":\"" + json_escape_mcp(err) + "\"}";
}

bool policy_admits_hash(const t81::axion::Policy& policy, const std::string& hash) {
  for (const auto& h : policy.allowed_tensor_hashes) {
    if (h == hash) return true;
  }
  for (const auto& h : policy.allowed_ternary_model_hashes) {
    if (h == hash) return true;
  }
  return false;
}

size_t policy_allowed_hash_count(const t81::axion::Policy& policy) {
  return policy.allowed_tensor_hashes.size() + policy.allowed_ternary_model_hashes.size();
}

int mode_rank(const std::string& m) {
  if (m == "observe-only") return 0;
  if (m == "warn") return 1;
  if (m == "fail-closed") return 2;
  return -1;
}

bool action_type_token(std::string_view text) {
  if (text.empty() || text.size() > 128) return false;
  for (unsigned char c : text) {
    if (std::isalnum(c) || c == '_' || c == '.' || c == ':' || c == '-') continue;
    return false;
  }
  return true;
}

void skip_policy_ws(std::string_view text, size_t& index) {
  while (index < text.size() && std::isspace(static_cast<unsigned char>(text[index]))) {
    ++index;
  }
}

bool consume_literal(std::string_view text, size_t& index, std::string_view literal) {
  if (text.substr(index).starts_with(literal)) {
    index += literal.size();
    return true;
  }
  return false;
}

// First structured `(require-axion-event (reason "<prefix><mode>"))` clause wins.
// A bare mention of `enforcement-mode:observe-only` in a comment or another string does not.
std::optional<std::string> match_reason_mode(std::string_view text,
                                             std::string_view reason_prefix) {
  static constexpr std::string_view kHead = "(require-axion-event";
  static constexpr std::string_view kModes[] = {"observe-only", "fail-closed", "warn"};
  size_t search = 0;
  while (search < text.size()) {
    const size_t found = text.find(kHead, search);
    if (found == std::string_view::npos) return std::nullopt;
    size_t index = found + kHead.size();
    skip_policy_ws(text, index);
    if (!consume_literal(text, index, "(reason")) {
      search = found + 1;
      continue;
    }
    skip_policy_ws(text, index);
    if (!consume_literal(text, index, "\"")) {
      search = found + 1;
      continue;
    }
    if (!consume_literal(text, index, reason_prefix)) {
      search = found + 1;
      continue;
    }
    std::optional<std::string> mode;
    for (const std::string_view candidate : kModes) {
      if (text.substr(index).starts_with(candidate) && index + candidate.size() < text.size() &&
          text[index + candidate.size()] == '"') {
        mode = std::string(candidate);
        index += candidate.size();
        break;
      }
    }
    if (!mode) {
      search = found + 1;
      continue;
    }
    if (!consume_literal(text, index, "\"")) {
      search = found + 1;
      continue;
    }
    skip_policy_ws(text, index);
    if (!consume_literal(text, index, ")")) {
      search = found + 1;
      continue;
    }
    skip_policy_ws(text, index);
    if (!consume_literal(text, index, ")")) {
      search = found + 1;
      continue;
    }
    return mode;
  }
  return std::nullopt;
}

std::string resolve_floor(const std::string& policy_text, const std::string& action_type) {
  if (action_type_token(action_type)) {
    const std::string prefix = "action-policy:" + action_type + "=";
    if (const auto mode = match_reason_mode(policy_text, prefix)) return *mode;
  }
  if (const auto mode = match_reason_mode(policy_text, "enforcement-mode:")) return *mode;
  return "fail-closed";
}

// KEV / Advisory containment helper: matches exact `(reason "<prefix><advisory_id>")` clauses.
bool policy_has_reason_literal(const std::string& policy_text, const std::string& literal) {
  if (literal.empty()) return false;
  const std::string needle = "(reason \"" + literal + "\")";
  return policy_text.find(needle) != std::string::npos;
}

int evaluate_advisory_trit(const std::string& policy_text, const std::string& advisory_id) {
  if (advisory_id.empty()) return 1;
  if (policy_has_reason_literal(policy_text, "block-advisory:" + advisory_id) ||
      policy_has_reason_literal(policy_text, "kev-block:" + advisory_id)) {
    return -1;
  }
  if (policy_has_reason_literal(policy_text, "defer-advisory:" + advisory_id)) {
    return 0;
  }
  return 1;
}

// Extracts all structured `(require-axion-event (reason "<prefix><value>"))`
// clauses from policy text without altering frozen public C++ headers.
std::vector<std::string> extract_reason_values(std::string_view text, std::string_view prefix,
                                               bool allow_spaces = false) {
  static constexpr std::string_view kHead = "(require-axion-event";
  std::vector<std::string> out;
  size_t search = 0;
  while (search < text.size()) {
    const size_t found = text.find(kHead, search);
    if (found == std::string_view::npos) break;
    size_t index = found + kHead.size();
    skip_policy_ws(text, index);
    if (!consume_literal(text, index, "(reason")) {
      search = found + 1;
      continue;
    }
    skip_policy_ws(text, index);
    if (!consume_literal(text, index, "\"") || !consume_literal(text, index, prefix)) {
      search = found + 1;
      continue;
    }
    const size_t val_start = index;
    while (index < text.size() && text[index] != '"' &&
           (allow_spaces || !std::isspace(static_cast<unsigned char>(text[index])))) {
      ++index;
    }
    const std::string_view val = text.substr(val_start, index - val_start);
    if (val.empty() || !consume_literal(text, index, "\"")) {
      search = found + 1;
      continue;
    }
    skip_policy_ws(text, index);
    if (!consume_literal(text, index, ")")) {
      search = found + 1;
      continue;
    }
    skip_policy_ws(text, index);
    if (!consume_literal(text, index, ")")) {
      search = found + 1;
      continue;
    }
    out.emplace_back(val);
    search = index;
  }
  return out;
}

std::vector<std::string> extract_required_prog_hashes(std::string_view text) {
  return extract_reason_values(text, "require-prog-sha3-512:");
}

bool glob_match_segment(std::string_view pat, std::string_view seg) {
  size_t pi = 0, si = 0;
  size_t star_p = std::string_view::npos, star_s = 0;
  while (si < seg.size()) {
    if (pi < pat.size() && (pat[pi] == '?' || pat[pi] == seg[si])) {
      ++pi;
      ++si;
    } else if (pi < pat.size() && pat[pi] == '*') {
      star_p = pi++;
      star_s = si;
    } else if (star_p != std::string_view::npos) {
      pi = star_p + 1;
      si = ++star_s;
    } else {
      return false;
    }
  }
  while (pi < pat.size() && pat[pi] == '*') ++pi;
  return pi == pat.size();
}

std::vector<std::string_view> split_posix_segments(std::string_view s) {
  std::vector<std::string_view> segs;
  size_t pos = 0;
  while (pos < s.size()) {
    while (pos < s.size() && s[pos] == '/') ++pos;
    if (pos >= s.size()) break;
    size_t end = s.find('/', pos);
    if (end == std::string_view::npos) end = s.size();
    const std::string_view seg = s.substr(pos, end - pos);
    if (seg != ".") segs.push_back(seg);
    pos = end;
  }
  return segs;
}

// Segment-aware POSIX glob matcher supporting `*`, `?`, and `**` (zero or more segments).
bool glob_match_path(std::string_view pattern, std::string_view rel_path) {
  if (pattern.empty() || pattern.size() > 4096 || rel_path.size() > 4096) return false;
  const auto p_segs = split_posix_segments(pattern);
  const auto t_segs = split_posix_segments(rel_path);
  const size_t P = p_segs.size();
  const size_t T = t_segs.size();
  if (P > 256 || T > 256) return false;
  std::vector<uint8_t> dp((P + 1) * (T + 1), 0);
  auto at = [&](size_t pi, size_t ti) -> uint8_t& { return dp[pi * (T + 1) + ti]; };
  at(P, T) = 1;
  for (size_t pi = P; pi > 0; --pi) {
    if (p_segs[pi - 1] == "**") {
      at(pi - 1, T) = at(pi, T);
    }
  }
  for (size_t pi = P; pi > 0; --pi) {
    const size_t i = pi - 1;
    for (size_t ti = T; ti > 0; --ti) {
      const size_t j = ti - 1;
      if (p_segs[i] == "**") {
        at(i, j) = (at(i + 1, j) || at(i, j + 1)) ? 1 : 0;
      } else if (glob_match_segment(p_segs[i], t_segs[j])) {
        at(i, j) = at(i + 1, j + 1);
      }
    }
  }
  return at(0, 0) != 0;
}

enum class PathCapVerdict { None, Allow, Defer, Deny };

struct PathCapResult {
  PathCapVerdict verdict = PathCapVerdict::None;
  std::string matched_rule;
  std::string rel_path;
  bool has_allow_rules = false;
};

// Evaluates path-scoped capability clauses in `.apl`:
//   `(require-axion-event (reason "deny-path:<glob>"))`  -> -1 (highest precedence)
//   `(require-axion-event (reason "defer-path:<glob>"))` ->  0
//   `(require-axion-event (reason "allow-path:<glob>"))` -> +1
PathCapResult evaluate_path_capability(const std::string& policy_text, const PathJail& jail,
                                       const fs::path& target_canon) {
  PathCapResult out;
  out.rel_path = jail.relative_posix(target_canon);
  const auto deny_pats = extract_reason_values(policy_text, "deny-path:");
  const auto defer_pats = extract_reason_values(policy_text, "defer-path:");
  const auto allow_pats = extract_reason_values(policy_text, "allow-path:");
  out.has_allow_rules = !allow_pats.empty();
  for (const auto& pat : deny_pats) {
    if (glob_match_path(pat, out.rel_path)) {
      out.verdict = PathCapVerdict::Deny;
      out.matched_rule = "deny-path:" + pat;
      return out;
    }
  }
  for (const auto& pat : defer_pats) {
    if (glob_match_path(pat, out.rel_path)) {
      out.verdict = PathCapVerdict::Defer;
      out.matched_rule = "defer-path:" + pat;
      return out;
    }
  }
  for (const auto& pat : allow_pats) {
    if (glob_match_path(pat, out.rel_path)) {
      out.verdict = PathCapVerdict::Allow;
      out.matched_rule = "allow-path:" + pat;
      return out;
    }
  }
  return out;
}

struct CmdCapResult {
  PathCapVerdict verdict = PathCapVerdict::None;
  std::string matched_rule;
  bool has_allow_rules = false;
};

bool glob_match_cmd(std::string_view pat, std::string_view text) {
  size_t p = 0, t = 0, star_p = std::string_view::npos, star_t = 0;
  while (t < text.size()) {
    if (p < pat.size() && (pat[p] == '?' || pat[p] == text[t])) {
      ++p;
      ++t;
    } else if (p < pat.size() && pat[p] == '*') {
      star_p = p++;
      star_t = t;
    } else if (star_p != std::string_view::npos) {
      p = star_p + 1;
      t = ++star_t;
    } else {
      return false;
    }
  }
  while (p < pat.size() && pat[p] == '*') ++p;
  return p == pat.size();
}

// Evaluates command/action-intent capability clauses in `.apl`:
//   `(require-axion-event (reason "deny-cmd:<glob>"))`  -> -1 (highest precedence)
//   `(require-axion-event (reason "defer-cmd:<glob>"))` ->  0
//   `(require-axion-event (reason "allow-cmd:<glob>"))` -> +1
CmdCapResult evaluate_command_capability(const std::string& policy_text, const std::string& cmd) {
  CmdCapResult out;
  const auto deny_pats = extract_reason_values(policy_text, "deny-cmd:", true);
  const auto defer_pats = extract_reason_values(policy_text, "defer-cmd:", true);
  const auto allow_pats = extract_reason_values(policy_text, "allow-cmd:", true);
  out.has_allow_rules = !allow_pats.empty();
  for (const auto& pat : deny_pats) {
    if (glob_match_cmd(pat, cmd)) {
      out.verdict = PathCapVerdict::Deny;
      out.matched_rule = "deny-cmd:" + pat;
      return out;
    }
  }
  for (const auto& pat : defer_pats) {
    if (glob_match_cmd(pat, cmd)) {
      out.verdict = PathCapVerdict::Defer;
      out.matched_rule = "defer-cmd:" + pat;
      return out;
    }
  }
  for (const auto& pat : allow_pats) {
    if (glob_match_cmd(pat, cmd)) {
      out.verdict = PathCapVerdict::Allow;
      out.matched_rule = "allow-cmd:" + pat;
      return out;
    }
  }
  return out;
}

std::string build_decision_reason_json(const std::string& code, const std::string& matched_rule,
                                       const std::string& rel_path, int trit) {
  const bool immutable = (code == "ERR_AXION_POLICY_IMMUTABLE" ||
                          code == "ERR_PATH_JAIL_VIOLATION" || rel_path == "axion_root.apl");
  const std::string constraint = !matched_rule.empty() ? matched_rule : code;
  if (immutable) {
    return "{\"fired_constraint\":\"" + json_escape_mcp(constraint) +
           "\",\"flippable\":false,\"minimal_delta\":{\"kind\":\"immutable_boundary\","
           "\"message\":\"cannot be flipped within current agent authority\"}}";
  }
  if (trit == 1) {
    return "{\"fired_constraint\":\"" + json_escape_mcp(constraint) +
           "\",\"flippable\":true,\"minimal_delta\":{\"kind\":\"none\"}}";
  }
  if (!rel_path.empty() &&
      (trit == 0 || matched_rule.rfind("defer-path:", 0) == 0 ||
       matched_rule.rfind("deny-path:", 0) == 0 || code == "ERR_POLICY_PATH_DENIED" ||
       code == "ERR_POLICY_PATH_DEFERRED")) {
    const std::string suggested = "(require-axion-event (reason \"allow-path:" + rel_path + "\"))";
    return "{\"fired_constraint\":\"" + json_escape_mcp(constraint) +
           "\",\"flippable\":true,\"minimal_delta\":{\"kind\":\"policy_rule\","
           "\"suggested_clause\":\"" +
           json_escape_mcp(suggested) + "\"}}";
  }
  return "{\"fired_constraint\":\"" + json_escape_mcp(constraint) +
         "\",\"flippable\":true,\"minimal_delta\":{\"kind\":\"policy_or_input_change\",\"code\":"
         "\"" +
         json_escape_mcp(code) + "\"}}";
}

std::string trim_ws(std::string s) {
  while (!s.empty() && (s.back() == '\n' || s.back() == '\r' || s.back() == ' ')) s.pop_back();
  return s;
}

std::string read_git_head_sha(const PathJail& jail, const fs::path& repo_root,
                              std::string& ref_out) {
  fs::path head_path;
  if (!jail.resolve(repo_root / ".git" / "HEAD", head_path)) return "unknown";
  std::ifstream ifs(head_path);
  if (!ifs) return "unknown";
  std::string line;
  std::getline(ifs, line);
  line = trim_ws(line);
  if (line.rfind("ref: ", 0) == 0) {
    ref_out = line.substr(5);
    fs::path ref_path;
    if (!jail.resolve(repo_root / ".git" / ref_out, ref_path)) return "ref-unpacked";
    std::ifstream rfs(ref_path);
    if (rfs) {
      std::string sha;
      std::getline(rfs, sha);
      return trim_ws(sha);
    }
    return "ref-unpacked";
  }
  ref_out = "detached";
  return line;
}

std::string build_tools_list_json() {
  return "["
         "{\"name\":\"t81.policy_validate\","
         "\"description\":\"Validate an Axion .apl policy in-process.\","
         "\"inputSchema\":{\"type\":\"object\",\"required\":[\"policy_path\"],"
         "\"properties\":{\"policy_path\":{\"type\":\"string\"},"
         "\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.policy_test\","
         "\"description\":\"Evaluate a SHA3-512 hash against an Axion .apl policy in-process.\","
         "\"inputSchema\":{\"type\":\"object\",\"required\":[\"policy_path\",\"model_hash\"],"
         "\"properties\":{\"policy_path\":{\"type\":\"string\"},\"model_hash\":{\"type\":"
         "\"string\"},\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.get_effective_policy\","
         "\"description\":\"Introspect authoritative .apl policy floor and SHA3-512 digest "
         "in-process.\","
         "\"inputSchema\":{\"type\":\"object\",\"required\":[\"policy_path\"],"
         "\"properties\":{\"policy_path\":{\"type\":\"string\"},\"action_type\":{\"type\":"
         "\"string\"},\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.gate_check\","
         "\"description\":\"Evaluate artifact admission with anti-downgrade per-action enforcement "
         "floor in-process.\","
         "\"inputSchema\":{\"type\":\"object\",\"required\":[\"artifact_path\",\"policy_path\"],"
         "\"properties\":{\"artifact_path\":{\"type\":\"string\"},\"policy_path\":{\"type\":"
         "\"string\"},"
         "\"action_type\":{\"type\":\"string\"},\"mode\":{\"type\":\"string\",\"enum\":[\"observe-"
         "only\",\"warn\",\"fail-closed\"]},\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.canonfs_fsck\","
         "\"description\":\"Verify CanonFS object hashes and snapshots in-process.\","
         "\"inputSchema\":{\"type\":\"object\",\"required\":[\"canonfs_root\"],"
         "\"properties\":{\"canonfs_root\":{\"type\":\"string\"},"
         "\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.determinism_hash\","
         "\"description\":\"Compute SHA3-512 digest of a file in-process.\","
         "\"inputSchema\":{\"type\":\"object\",\"required\":[\"path\"],"
         "\"properties\":{\"path\":{\"type\":\"string\"},"
         "\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.session_bootstrap\","
         "\"description\":\"Return a compact, live ground-truth workspace packet (git HEAD, "
         "PUBLIC_API_LOCK digest, registry, Axion policy, and receipt ledger status) in one "
         "call.\","
         "\"inputSchema\":{\"type\":\"object\","
         "\"properties\":{\"repo_root\":{\"type\":\"string\"},"
         "\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.tx_begin\","
         "\"description\":\"Begin an atomic single-file or multi-file group transaction by sealing "
         "SHA3-512 verified backups before mutation (with optional per-agent isolated staging).\","
         "\"inputSchema\":{\"type\":\"object\",\"required\":[\"backup_dir\"],"
         "\"properties\":{\"target_path\":{\"type\":\"string\"},"
         "\"target_paths\":{\"type\":\"array\",\"items\":{\"type\":\"string\"}},"
         "\"backup_dir\":{\"type\":\"string\"},\"agent_id\":{\"type\":\"string\"},"
         "\"isolated\":{\"type\":\"boolean\"},\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.tx_commit\","
         "\"description\":\"Commit an active single-file or multi-file transaction after required "
         ".apl policy (hash allowlist or path-scoped allow/defer/deny), concurrency, capability-"
         "budget, optional CanonFS SBDR1T2D, and T81VM subgraph checks. Seals signed Ed25519 "
         "RFC-00D4 receipts for +1 Allow, 0 Defer (with CanonFS quarantine), and -1 Deny.\","
         "\"inputSchema\":{\"type\":\"object\",\"required\":[\"tx_id\",\"policy_path\"],"
         "\"properties\":{\"tx_id\":{\"type\":\"string\"},\"policy_path\":{\"type\":\"string\"},"
         "\"agent_id\":{\"type\":\"string\"},\"expected_parent_sha3_512\":{\"type\":\"string\"},"
         "\"canonfs_root\":{\"type\":\"string\"},\"sbdr_path\":{\"type\":\"string\"},"
         "\"bytecode_hex\":{\"type\":\"string\"},"
         "\"max_abs_err\":{\"type\":\"integer\"},\"dualrail_fallback_count\":{\"type\":\"integer\"}"
         ","
         "\"repeat_sha3_identical\":{\"type\":\"boolean\"},"
         "\"auto_abort_on_deny\":{\"type\":\"boolean\"},"
         "\"source_plane\":{\"type\":\"string\",\"enum\":[\"deterministic\",\"stochastic\","
         "\"hybrid\"]},"
         "\"target_plane\":{\"type\":\"string\",\"enum\":[\"deterministic\",\"stochastic\","
         "\"hybrid\"]},"
         "\"transition_kind\":{\"type\":\"string\",\"enum\":[\"execution_path\",\"transition_"
         "path\"]},"
         "\"reproducibility_class\":{\"type\":\"string\",\"enum\":[\"deterministic\",\"seeded_"
         "probabilistic\",\"external_probabilistic\"]},"
         "\"hybrid_reconciled\":{\"type\":\"boolean\"},"
         "\"hybrid_verdict_trit\":{\"type\":\"integer\"},"
         "\"state_a_ref\":{\"type\":\"string\"},"
         "\"expected_read_hashes\":{\"type\":\"object\"},"
         "\"justification\":{\"type\":\"string\"},"
         "\"alternatives\":{\"type\":\"array\",\"items\":{\"type\":\"string\"}},"
         "\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.tx_abort\","
         "\"description\":\"Abort an active file transaction and restore the exact pre-mutation "
         "bytes verified by SHA3-512.\","
         "\"inputSchema\":{\"type\":\"object\",\"required\":[\"tx_id\"],"
         "\"properties\":{\"tx_id\":{\"type\":\"string\"},"
         "\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.verify_subgraph\","
         "\"description\":\"Statically verify a narrowed TISC tensor+policy subgraph "
         "(WeightsLoad->ChkShape->AxVerify->TMatMul->Halt) before execution and return its "
         "SHA3-512 digest and recommended Dual-Rail backend.\","
         "\"inputSchema\":{\"type\":\"object\","
         "\"properties\":{\"bytecode_path\":{\"type\":\"string\"},\"bytecode_hex\":{\"type\":"
         "\"string\"},\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.run_subgraph\","
         "\"description\":\"Statically verify and execute a narrowed TISC subgraph inside T81VM "
         "under Axion policy enforcement, returning a canonical SHA3-512 execution receipt.\","
         "\"inputSchema\":{\"type\":\"object\","
         "\"properties\":{\"bytecode_path\":{\"type\":\"string\"},\"bytecode_hex\":{\"type\":"
         "\"string\"},\"policy_path\":{\"type\":\"string\"},\"canonfs_root\":{\"type\":"
         "\"string\"},\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.diff_check\","
         "\"description\":\"Audit exact Hamming weight-flip distance between two Dual-Rail (P,N) "
         "bitplane checkpoints against a fail-closed max_flip_pct budget.\","
         "\"inputSchema\":{\"type\":\"object\",\"required\":[\"base_pos_path\",\"base_neg_path\","
         "\"candidate_pos_path\",\"candidate_neg_path\"],"
         "\"properties\":{\"base_pos_path\":{\"type\":\"string\"},\"base_neg_path\":{\"type\":"
         "\"string\"},\"candidate_pos_path\":{\"type\":\"string\"},\"candidate_neg_path\":{"
         "\"type\":\"string\"},\"max_flip_pct\":{\"type\":\"number\"},"
         "\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.memory_search\","
         "\"description\":\"Zero-float deterministic top-K similarity search over a Dual-Rail "
         "(P,N) agent memory index, returning exact integer scores and a SHA3-512 retrieval "
         "receipt.\","
         "\"inputSchema\":{\"type\":\"object\",\"required\":[\"index_pos_path\","
         "\"index_neg_path\",\"query_pos_path\",\"query_neg_path\",\"dim\"],"
         "\"properties\":{\"index_pos_path\":{\"type\":\"string\"},\"index_neg_path\":{\"type\":"
         "\"string\"},\"query_pos_path\":{\"type\":\"string\"},\"query_neg_path\":{\"type\":"
         "\"string\"},\"dim\":{\"type\":\"integer\"},\"top_k\":{\"type\":\"integer\"},"
         "\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.adapter_apply\","
         "\"description\":\"Compose a Dual-Rail ternary adapter delta (dense pos/neg or compact "
         "SBDR1 sparse-block wire format) onto base weights via zero-dequantization saturated "
         "addition clamp(W + delta, -1, +1) with a fail-closed max_flip_pct gate and SHA3-512 "
         "adapter receipt.\","
         "\"inputSchema\":{\"type\":\"object\",\"required\":[\"base_pos_path\",\"base_neg_path\","
         "\"out_pos_path\",\"out_neg_path\"],"
         "\"properties\":{\"base_pos_path\":{\"type\":\"string\"},\"base_neg_path\":{\"type\":"
         "\"string\"},\"delta_pos_path\":{\"type\":\"string\"},\"delta_neg_path\":{\"type\":"
         "\"string\"},\"delta_sbdr_path\":{\"type\":\"string\"},\"out_pos_path\":{\"type\":"
         "\"string\"},\"out_neg_path\":{\"type\":\"string\"},\"max_flip_pct\":{\"type\":"
         "\"number\"},\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.receipt_inspect\","
         "\"description\":\"Read-only inspection and filtered querying of a CanonFS RFC-00D4 "
         "receipt ledger: verifies object integrity, Ed25519 signatures, and quarantine "
         "resolution state without granting approval authority.\","
         "\"inputSchema\":{\"type\":\"object\","
         "\"properties\":{\"ledger_dir\":{\"type\":\"string\"},"
         "\"receipt_ref\":{\"type\":\"string\"},\"quarantine_ref\":{\"type\":\"string\"},"
         "\"agent_id\":{\"type\":\"string\"},\"verdict\":{\"type\":\"string\"},"
         "\"trit\":{\"type\":\"integer\"},\"status\":{\"type\":\"string\","
         "\"enum\":[\"pending\",\"approved\",\"rejected\"]},\"limit\":{\"type\":\"integer\"},"
         "\"compact\":{\"type\":\"boolean\"}}}},"

         "{\"name\":\"t81.policy_preflight\","
         "\"description\":\"Read-only dry-run policy evaluation for candidate file paths and/or "
         "shell commands under an Axion .apl policy: returns per-item {-1, 0, +1} verdicts, "
         "matched rules, and minimal deltas with zero transaction or ledger side effects.\","
         "\"inputSchema\":{\"type\":\"object\",\"required\":[\"policy_path\"],"
         "\"properties\":{\"policy_path\":{\"type\":\"string\"},"
         "\"paths\":{\"type\":\"array\",\"items\":{\"type\":\"string\"}},"
         "\"commands\":{\"type\":\"array\",\"items\":{\"type\":\"string\"}},"
         "\"compact\":{\"type\":\"boolean\"}}}}"
         "]";
}

std::string detect_host_capabilities_json() {
#if defined(__aarch64__) && defined(__ARM_NEON)
  const char* cpu_simd = "arm64_neon";
#elif defined(__x86_64__) && defined(__AVX2__)
  const char* cpu_simd = "x86_64_avx2";
#else
  const char* cpu_simd = "scalar";
#endif
#if defined(__APPLE__) && defined(__aarch64__)
  const char* gpu_backend = "metal_unified_memory";
#else
  const char* gpu_backend = "none";
#endif
  return std::string("{\"cpu_simd\":\"") + cpu_simd + "\",\"gpu_backend\":\"" + gpu_backend +
         "\",\"dualrail_layout\":\"DualRail_PN_64\",\"bytes_per_trit\":0.25,"
         "\"bit_exact_cross_device_sha3_512\":true,"
         "\"dualrail_crossover\":{\"min_k\":64,\"min_mn\":64,\"reuse_k_star\":4,"
         "\"gpu_fused_min_matmuls\":4},"
         "\"regime_routing\":{"
         "\"R1_ternary_act\":{\"dense\":\"DualRail_PN_64\",\"sparse_min_pct\":50,"
         "\"sparse_kernel\":\"SBDR128_SIMD\",\"gpu_kernel\":\"GPU_R1_DualRail_Pop\","
         "\"gpu_sparse_kernel\":\"GPU_R1_BitmaskSkip_Pop\",\"gpu_sparse_min_pct\":75,"
         "\"m1_high_sparsity_min_pct\":90,\"m1_high_sparsity_kernel\":\"CPU_1T_SBDR128_SIMD\","
         "\"m1_low_sparsity_max_pct\":50,\"gpu_min_batch\":4,"
         "\"k_star_prepacked\":0,\"k_star_simd4t_vs_gpu_int4\":2,"
         "\"k_star_simd4t_vs_cpu_int4\":3,\"avoid_per_layer_cpu_thread_barrier\":true},"
         "\"R2_int8_act\":{\"m1_to_4\":\"CPU_4T_INT4W\",\"m16_plus\":\"CPU_4T_INT8W\","
         "\"avoid_cpu_dualrail_unpack\":true}}}";
}

bool decode_hex_bytes(std::string_view hex, std::vector<uint8_t>& out) {
  if (hex.size() % 2 != 0) return false;
  out.clear();
  out.reserve(hex.size() / 2);
  auto nibble = [](char c) -> int {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return 10 + (c - 'a');
    if (c >= 'A' && c <= 'F') return 10 + (c - 'A');
    return -1;
  };
  for (size_t i = 0; i < hex.size(); i += 2) {
    int hi = nibble(hex[i]);
    int lo = nibble(hex[i + 1]);
    if (hi < 0 || lo < 0) return false;
    out.push_back(static_cast<uint8_t>((hi << 4) | lo));
  }
  return true;
}

bool try_load_tisc_archive_bytes(const PathJail& jail, const std::vector<uint8_t>& raw,
                                 t81::tisc::Program& out_prog) {
  if (raw.size() < 88) return false;
  uint64_t ic = 0;
  std::memcpy(&ic, raw.data(), sizeof(uint64_t));
  if (ic == 0 || ic > 10'000'000ULL) return false;
  if (ic > (raw.size() - 8ULL) / 18ULL) return false;
  if (8ULL + ic * 18ULL + 80ULL > raw.size()) return false;
  std::error_code ec;
  const fs::path tmp_dir = !jail.roots.empty() ? jail.roots.front() : fs::temp_directory_path(ec);
  if (ec || tmp_dir.empty()) return false;
  static std::atomic<uint64_t> g_tmp_seq{0};
  const uint64_t seq = ++g_tmp_seq;
  const std::string full_sha = sha3_512_hex(raw);
  const size_t colon_pos = full_sha.rfind(':');
  const std::string hex_only =
      (colon_pos != std::string::npos) ? full_sha.substr(colon_pos + 1) : full_sha;
  const std::string tag =
      hex_only.substr(0, std::min<size_t>(16, hex_only.size())) + "_" + std::to_string(seq);
  const fs::path tmp_in = tmp_dir / (".t81_mcp_in_" + tag + ".tisc");
  const fs::path tmp_rt = tmp_dir / (".t81_mcp_rt_" + tag + ".tisc");
  auto cleanup = [&]() {
    std::error_code rm_ec;
    fs::remove(tmp_in, rm_ec);
    fs::remove(tmp_rt, rm_ec);
  };
  try {
    {
      std::ofstream os(tmp_in, std::ios::binary | std::ios::trunc);
      if (!os) {
        cleanup();
        return false;
      }
      os.write(reinterpret_cast<const char*>(raw.data()), static_cast<std::streamsize>(raw.size()));
      if (!os.good()) {
        cleanup();
        return false;
      }
    }
    auto prog = t81::tisc::load_program(tmp_in.string());
    t81::tisc::save_program(prog, tmp_rt.string());
    std::vector<uint8_t> rt_bytes;
    {
      std::ifstream rt(tmp_rt, std::ios::binary);
      rt_bytes.assign(std::istreambuf_iterator<char>(rt), std::istreambuf_iterator<char>());
    }
    cleanup();
    if (rt_bytes != raw) return false;
    out_prog = std::move(prog);
    return true;
  } catch (...) {
    cleanup();
    return false;
  }
}

bool decode_tisc_program_payload(const PathJail& jail, const std::vector<uint8_t>& raw,
                                 t81::tisc::Program& out_prog, std::string& err_code) {
  if (raw.empty()) {
    err_code = "REJECT_TRUNCATED_BYTECODE";
    return false;
  }
  if (try_load_tisc_archive_bytes(jail, raw, out_prog)) {
    return true;
  }
  std::vector<std::byte> bvec(raw.size());
  std::memcpy(bvec.data(), raw.data(), raw.size());
  auto dec = t81::tisc::decode(bvec);
  if (!dec.has_value()) {
    err_code = dec.error() == t81::tisc::EncodingError::Truncated ? "REJECT_TRUNCATED_BYTECODE"
                                                                  : "REJECT_INVALID_OPCODE";
    return false;
  }
  out_prog = std::move(dec.value());
  return true;
}

bool program_uses_canonfs_opcodes(const t81::tisc::Program& program) {
  return std::any_of(program.insns.begin(), program.insns.end(), [](const t81::tisc::Insn& insn) {
    using Op = t81::tisc::Opcode;
    return insn.opcode == Op::TLoadHash || insn.opcode == Op::WLOAD ||
           insn.opcode == Op::WeightsLoad || insn.opcode == Op::AxRead || insn.opcode == Op::AxSet;
  });
}

struct SubgraphVerifyResult {
  bool ok = false;
  std::string verdict;
  size_t matmul_count = 0;
};

SubgraphVerifyResult verify_tisc_subgraph(const t81::tisc::Program& prog) {
  using t81::tisc::Opcode;
  if (prog.insns.empty()) return {false, "REJECT_EMPTY_PROGRAM", 0};
  std::unordered_set<int32_t> loaded, shaped, verified, computed;
  bool saw_halt = false;
  size_t matmuls = 0;
  size_t pure_compute_ops = 0;
  for (const auto& insn : prog.insns) {
    if (saw_halt) return {false, "REJECT_TRAILING_CODE_AFTER_HALT", matmuls};
    switch (insn.opcode) {
      case Opcode::Nop:
        break;
      case Opcode::LoadImm:
      case Opcode::Mov:
      case Opcode::Add:
      case Opcode::Sub:
      case Opcode::Mul:
      case Opcode::Div:
      case Opcode::Mod:
      case Opcode::Inc:
      case Opcode::Dec:
      case Opcode::Cmp:
      case Opcode::Less:
      case Opcode::LessEqual:
      case Opcode::Greater:
      case Opcode::GreaterEqual:
      case Opcode::Equal:
      case Opcode::NotEqual:
      case Opcode::I2F:
      case Opcode::F2I:
      case Opcode::FAdd:
      case Opcode::FSub:
      case Opcode::FMul:
      case Opcode::FDiv:
      case Opcode::TVecAdd:
      case Opcode::TVecSub:
      case Opcode::TVecMul:
      case Opcode::TTranspose:
      case Opcode::TRMSNorm:
      case Opcode::TRoPE:
      case Opcode::TSiLU:
      case Opcode::TSoftmax:
      case Opcode::TExp:
      case Opcode::TSqrt:
      case Opcode::TTenDot:
      case Opcode::TATTN:
      case Opcode::EMBED:
      case Opcode::TWEMBED:
      case Opcode::GATHER:
      case Opcode::SCATTER:
      case Opcode::TQUANT:
      case Opcode::TACT:
      case Opcode::TERNACCUM:
      case Opcode::TGet:
      case Opcode::TShape:
      case Opcode::TNew:
        computed.insert(insn.a);
        ++pure_compute_ops;
        break;
      case Opcode::TSet:
      case Opcode::Print:
        ++pure_compute_ops;
        break;
      case Opcode::Jump:
      case Opcode::JumpIfZero:
      case Opcode::JumpIfNotZero:
        if (insn.a < 0 || static_cast<size_t>(insn.a) >= prog.insns.size()) {
          return {false, "REJECT_JUMP_OUT_OF_BOUNDS", matmuls};
        }
        ++pure_compute_ops;
        break;
      case Opcode::WeightsLoad:
      case Opcode::TLoadHash:
      case Opcode::WLOAD:
        loaded.insert(insn.a);
        computed.insert(insn.a);
        break;
      case Opcode::ChkShape:
        if (loaded.contains(insn.b)) {
          shaped.insert(insn.b);
          computed.insert(insn.a);
        } else if (loaded.contains(insn.a)) {
          shaped.insert(insn.a);
        } else {
          return {false, "REJECT_SHAPE_BEFORE_LOAD", matmuls};
        }
        break;
      case Opcode::AxVerify:
        if (!loaded.contains(insn.b)) return {false, "REJECT_POLICY_BEFORE_LOAD", matmuls};
        verified.insert(insn.b);
        computed.insert(insn.a);
        break;
      case Opcode::TMatMul:
      case Opcode::TWMATMUL:
        if (loaded.contains(insn.c)) {
          if (!shaped.contains(insn.c)) return {false, "REJECT_UNCHECKED_SHAPE", matmuls};
          if (!verified.contains(insn.c)) return {false, "REJECT_UNVERIFIED_POLICY", matmuls};
        } else if (!computed.contains(insn.c)) {
          return {false, "REJECT_UNLOADED_WEIGHT", matmuls};
        }
        computed.insert(insn.a);
        ++matmuls;
        break;
      case Opcode::Halt:
        saw_halt = true;
        break;
      default:
        return {false, "REJECT_DISALLOWED_OPCODE", matmuls};
    }
  }
  if (!saw_halt) return {false, "REJECT_MISSING_HALT", matmuls};
  if (matmuls == 0 && pure_compute_ops == 0) return {false, "REJECT_NO_COMPUTE", 0};
  return {true, "VERIFIED_OK", matmuls};
}

}  // namespace

int run_mcp_serve(const std::vector<std::string>& command_args,
                  const std::function<int(const std::string&)>& run_canonfs_fsck_json) {
  if (command_args.empty() || command_args[0] != "serve") {
    std::cerr << "Usage: t81 mcp serve [--root PATH]...\n"
              << "Run 't81 help mcp' to list all 15 native MCP tools.\n";
    return 1;
  }

  std::vector<fs::path> root_args;
  for (size_t i = 1; i < command_args.size(); ++i) {
    const std::string& arg = command_args[i];
    if (arg == "--root") {
      if (i + 1 >= command_args.size() || command_args[i + 1].empty()) {
        std::cerr << "t81 mcp serve: --root requires a path\n";
        return 1;
      }
      root_args.emplace_back(command_args[++i]);
    } else if (arg.rfind("--root=", 0) == 0) {
      const std::string value = arg.substr(std::string("--root=").size());
      if (value.empty()) {
        std::cerr << "t81 mcp serve: --root requires a path\n";
        return 1;
      }
      root_args.emplace_back(value);
    } else {
      std::cerr << "t81 mcp serve: unknown argument '" << arg << "'\n"
                << "Usage: t81 mcp serve [--root PATH]...\n";
      return 1;
    }
  }
  if (root_args.empty()) {
    std::error_code cwd_ec;
    const fs::path cwd = fs::current_path(cwd_ec);
    if (cwd_ec) {
      std::cerr << "t81 mcp serve: could not resolve the working directory\n";
      return 1;
    }
    root_args.push_back(cwd);
  }

  PathJail jail;
  jail.roots.reserve(root_args.size());
  for (const fs::path& root_arg : root_args) {
    std::error_code ec;
    const fs::path canon = fs::weakly_canonical(root_arg, ec);
    std::error_code dir_ec;
    if (ec || !fs::is_directory(canon, dir_ec)) {
      std::cerr << "t81 mcp serve: --root is not a directory: " << root_arg.string() << "\n";
      return 1;
    }
    jail.roots.push_back(canon.lexically_normal());
  }

  std::unordered_map<std::string, ActiveTx> active_txs;
  std::unordered_map<std::string, std::string> last_commit_receipts;
  uint64_t tx_counter = 0;

  // M2 Persistent MCP Receipt Ledger: per-session native Ed25519 keypair + lazy CanonFS store.
  const t81::crypto::Ed25519KeyPair session_kp = t81::crypto::ed25519_generate_keypair();
  const std::string session_pub_pem = t81::crypto::export_public_key_pem(session_kp.public_key);
  std::shared_ptr<t81::canonfs::Driver> receipt_canonfs;
  std::shared_ptr<t81::canonfs::Driver> quarantine_blob_canonfs;
  auto ensure_receipt_canonfs =
      [&](const fs::path& explicit_root) -> std::shared_ptr<t81::canonfs::Driver> {
    try {
      if (!explicit_root.empty()) {
        std::error_code ec;
        if (fs::exists(explicit_root, ec) && !fs::is_directory(explicit_root, ec)) {
          return nullptr;
        }
        auto d = std::shared_ptr<t81::canonfs::Driver>(
            t81::canonfs::make_persistent_driver(explicit_root));
        if (d) return d;
        return nullptr;
      }
      if (!receipt_canonfs) {
        const fs::path ledger_dir = jail.roots.front() / ".t81_receipt_ledger";
        std::error_code ec;
        if (fs::exists(ledger_dir, ec) && !fs::is_directory(ledger_dir, ec)) {
          return nullptr;
        }
        receipt_canonfs =
            std::shared_ptr<t81::canonfs::Driver>(t81::canonfs::make_persistent_driver(ledger_dir));
      }
      return receipt_canonfs;
    } catch (const std::exception&) {
      return nullptr;
    }
  };
  auto ensure_quarantine_blob_canonfs = [&]() -> std::shared_ptr<t81::canonfs::Driver> {
    try {
      if (!quarantine_blob_canonfs) {
        const fs::path ledger_dir = jail.roots.front() / ".t81_receipt_ledger";
        std::error_code ec;
        if (fs::exists(ledger_dir, ec) && !fs::is_directory(ledger_dir, ec)) {
          return nullptr;
        }
        const fs::path qblob_dir = ledger_dir / "quarantine_blobs";
        if (fs::exists(qblob_dir, ec) && !fs::is_directory(qblob_dir, ec)) {
          return nullptr;
        }
        quarantine_blob_canonfs =
            std::shared_ptr<t81::canonfs::Driver>(t81::canonfs::make_persistent_driver(qblob_dir));
      }
      return quarantine_blob_canonfs;
    } catch (const std::exception&) {
      return nullptr;
    }
  };
  auto persist_and_sign_receipt =
      [&](const fs::path& explicit_canonfs_root, const std::string& meaning_json,
          const std::string& evidence_json, const std::string& authority_json,
          std::string& out_ref_hex, std::string& out_sig_b64, std::string& out_err_code,
          std::string& out_err_msg) -> bool {
    const std::string payload =
        t81::crypto::rfc00d4_canonical_signing_payload(meaning_json, evidence_json, authority_json);
    out_sig_b64 =
        t81::crypto::sign_rfc00d4_payload_b64(session_kp.seed, session_kp.public_key, payload);
    if (!t81::crypto::verify_rfc00d4_payload_b64(session_kp.public_key, payload, out_sig_b64)) {
      out_err_code = "ERR_RECEIPT_VERIFY_FAILED";
      out_err_msg = "native Ed25519 self-verification failed for sealed MCP receipt";
      return false;
    }
    auto drv = ensure_receipt_canonfs(explicit_canonfs_root);
    if (!drv) {
      out_err_code = "ERR_EVIDENCE_PERSIST_FAILED";
      out_err_msg = "failed to initialize CanonFS persistent receipt ledger";
      return false;
    }
    const std::string pub_pem = t81::crypto::export_public_key_pem(session_kp.public_key);
    const std::string sealed = "{\"schema\":\"t81.provider.evidence.v1\",\"payload\":" + payload +
                               ",\"ed25519_signature_b64\":\"" + out_sig_b64 +
                               "\",\"public_key_pem\":\"" + json_escape_mcp(pub_pem) + "\"}";
    std::vector<std::byte> raw_bytes(sealed.size());
    std::memcpy(raw_bytes.data(), sealed.data(), sealed.size());
    auto wres = drv->write_object(t81::canonfs::ObjectType::RawBlock, raw_bytes);
    if (!wres.has_value()) {
      out_err_code = "ERR_EVIDENCE_PERSIST_FAILED";
      out_err_msg = "failed to persist sealed receipt into CanonFS";
      return false;
    }
    auto rres = drv->read_object_bytes(wres.value());
    if (!rres.has_value() || rres.value().size() != raw_bytes.size() ||
        std::memcmp(rres.value().data(), raw_bytes.data(), raw_bytes.size()) != 0) {
      out_err_code = "ERR_EVIDENCE_PERSIST_FAILED";
      out_err_msg = "CanonFS read-back verification failed for sealed receipt";
      return false;
    }
    std::ostringstream oss;
    oss << std::hex << std::setfill('0');
    for (uint8_t b : wres.value().hash.h.bytes) oss << std::setw(2) << static_cast<unsigned>(b);
    out_ref_hex = oss.str();
    return true;
  };
  auto persist_raw_ledger_object = [&](const fs::path& explicit_canonfs_root, const uint8_t* data,
                                       size_t size, std::string& out_ref_hex) -> bool {
    try {
      auto drv = ensure_receipt_canonfs(explicit_canonfs_root);
      if (!drv) return false;
      std::vector<std::byte> raw_bytes(size);
      if (size > 0 && data != nullptr) {
        std::memcpy(raw_bytes.data(), data, size);
      }
      auto wres = drv->write_object(t81::canonfs::ObjectType::RawBlock, raw_bytes);
      if (!wres.has_value()) return false;
      auto rres = drv->read_object_bytes(wres.value());
      if (!rres.has_value() || rres.value().size() != raw_bytes.size() ||
          (size > 0 && std::memcmp(rres.value().data(), raw_bytes.data(), raw_bytes.size()) != 0)) {
        return false;
      }
      std::ostringstream oss;
      oss << std::hex << std::setfill('0');
      for (uint8_t b : wres.value().hash.h.bytes) oss << std::setw(2) << static_cast<unsigned>(b);
      out_ref_hex = oss.str();
      return true;
    } catch (const std::exception&) {
      return false;
    }
  };
  auto persist_quarantine_blob = [&](const uint8_t* data, size_t size,
                                     std::string& out_ref_hex) -> bool {
    try {
      auto drv = ensure_quarantine_blob_canonfs();
      if (!drv) return false;
      std::vector<std::byte> raw_bytes(size);
      if (size > 0 && data != nullptr) {
        std::memcpy(raw_bytes.data(), data, size);
      }
      auto wres = drv->write_object(t81::canonfs::ObjectType::RawBlock, raw_bytes);
      if (!wres.has_value()) return false;
      auto rres = drv->read_object_bytes(wres.value());
      if (!rres.has_value() || rres.value().size() != raw_bytes.size() ||
          (size > 0 && std::memcmp(rres.value().data(), raw_bytes.data(), raw_bytes.size()) != 0)) {
        return false;
      }
      std::ostringstream oss;
      oss << std::hex << std::setfill('0');
      for (uint8_t b : wres.value().hash.h.bytes) oss << std::setw(2) << static_cast<unsigned>(b);
      out_ref_hex = oss.str();
      return true;
    } catch (const std::exception&) {
      return false;
    }
  };

  auto extract_top_level_rpc_id = [](std::string_view src) -> std::optional<std::string> {
    size_t pos = 0;
    while (pos < src.size() &&
           (src[pos] == ' ' || src[pos] == '\t' || src[pos] == '\r' || src[pos] == '\n')) {
      ++pos;
    }
    if (pos >= src.size() || src[pos] != '{') return std::nullopt;
    ++pos;
    int depth = 1;
    bool expecting_key = true;
    std::optional<std::string> found_id;
    while (pos < src.size() && depth > 0) {
      while (pos < src.size() &&
             (src[pos] == ' ' || src[pos] == '\t' || src[pos] == '\r' || src[pos] == '\n')) {
        ++pos;
      }
      if (pos >= src.size()) break;
      const char ch = src[pos];
      if (depth == 1 && expecting_key && ch == '"') {
        const size_t key_start = pos++;
        while (pos < src.size()) {
          const char kc = src[pos++];
          if (kc == '\\') {
            if (pos < src.size()) ++pos;
          } else if (kc == '"') {
            break;
          }
        }
        const std::string_view raw_key = src.substr(key_start, pos - key_start);
        expecting_key = false;
        while (pos < src.size() &&
               (src[pos] == ' ' || src[pos] == '\t' || src[pos] == '\r' || src[pos] == '\n')) {
          ++pos;
        }
        if (pos >= src.size() || src[pos] != ':') return std::nullopt;
        ++pos;
        while (pos < src.size() &&
               (src[pos] == ' ' || src[pos] == '\t' || src[pos] == '\r' || src[pos] == '\n')) {
          ++pos;
        }
        if (raw_key == "\"id\"" && pos < src.size()) {
          if (found_id.has_value()) return std::nullopt;
          if (src[pos] == '"') {
            const size_t id_start = pos++;
            while (pos < src.size()) {
              const char ic = src[pos++];
              if (static_cast<unsigned char>(ic) < 0x20U) return std::nullopt;
              if (ic == '\\') {
                if (pos >= src.size()) return std::nullopt;
                ++pos;
              } else if (ic == '"') {
                const std::string_view id_slice = src.substr(id_start, pos - id_start);
                JsonNode id_node;
                ScopedJsonParser id_parser(id_slice);
                if (!id_parser.parse(id_node) || id_node.kind != JsonNode::Kind::String) {
                  return std::nullopt;
                }
                found_id = id_node.raw;
                break;
              }
            }
            if (!found_id.has_value()) return std::nullopt;
          } else if (src[pos] == '-' || (src[pos] >= '0' && src[pos] <= '9')) {
            const size_t id_start = pos;
            if (src[pos] == '-') ++pos;
            if (pos >= src.size() || src[pos] < '0' || src[pos] > '9') return std::nullopt;
            while (pos < src.size() && src[pos] >= '0' && src[pos] <= '9') ++pos;
            found_id = std::string(src.substr(id_start, pos - id_start));
          } else {
            return std::nullopt;
          }
        }
        continue;
      }
      if (ch == '"') {
        ++pos;
        while (pos < src.size()) {
          const char sc = src[pos++];
          if (sc == '\\') {
            if (pos < src.size()) ++pos;
          } else if (sc == '"') {
            break;
          }
        }
      } else if (ch == '{' || ch == '[') {
        ++depth;
        ++pos;
      } else if (ch == '}' || ch == ']') {
        --depth;
        ++pos;
      } else if (ch == ',' && depth == 1) {
        expecting_key = true;
        ++pos;
      } else {
        ++pos;
      }
    }
    return depth == 0 ? found_id : std::nullopt;
  };

  std::string line;
  while (std::getline(std::cin, line)) {
    if (line.find_first_not_of(" \t\r\n") == std::string::npos) continue;
    JsonNode req;
    ScopedJsonParser parser(line);
    if (!parser.parse(req)) {
      const auto fallback_id = extract_top_level_rpc_id(line);
      if (fallback_id.has_value()) {
        std::cout << "{\"jsonrpc\":\"2.0\",\"id\":" << *fallback_id
                  << ",\"error\":{\"code\":-32700,\"message\":\"Parse error: invalid RFC 8259 JSON "
                     "or duplicate object key\"}}\n"
                  << std::flush;
      }
      continue;
    }
    if (req.kind != JsonNode::Kind::Object) {
      continue;
    }
    const auto id_it = req.obj.find("id");
    const bool has_id = (id_it != req.obj.end() && id_it->second.kind != JsonNode::Kind::Null);
    const std::string id = has_id ? id_it->second.raw : "null";
    const std::string method = arg_str(req, "method");
    // Per JSON-RPC 2.0 / MCP spec, notifications carry no id and must not receive a response.
    if (!has_id || method.rfind("notifications/", 0) == 0) {
      continue;
    }
    if (method == "initialize") {
      std::cout << "{\"jsonrpc\":\"2.0\",\"id\":" << id
                << ",\"result\":{\"protocolVersion\":\"2024-11-05\",\"serverInfo\":{\"name\":\"t81-"
                   "native-mcp\",\"version\":\""
                << T81_VERSION_STR << "\"},\"capabilities\":{\"tools\":{}}}}\n"
                << std::flush;
    } else if (method == "ping") {
      std::cout << "{\"jsonrpc\":\"2.0\",\"id\":" << id << ",\"result\":{}}\n" << std::flush;
    } else if (method == "tools/list") {
      std::cout << "{\"jsonrpc\":\"2.0\",\"id\":" << id
                << ",\"result\":{\"tools\":" << build_tools_list_json() << "}}\n"
                << std::flush;
    } else if (method == "tools/call") {
      static const JsonNode kEmptyObj{JsonNode::Kind::Object, {}, "{}", {}, {}};
      const auto params_it = req.obj.find("params");
      const JsonNode& params =
          (params_it != req.obj.end() && params_it->second.kind == JsonNode::Kind::Object)
              ? params_it->second
              : kEmptyObj;
      const std::string name = arg_str(params, "name");
      const auto args_it = params.obj.find("arguments");
      const JsonNode& args =
          (args_it != params.obj.end() && args_it->second.kind == JsonNode::Kind::Object)
              ? args_it->second
              : kEmptyObj;
      std::string structured = "{\"ok\":false,\"error\":\"unknown tool\",\"hint\":\"call "
                               "tools/list to inspect valid tool names and inputSchema\"}";

      if (name == "t81.policy_validate" || name == "t81.policy_test" ||
          name == "t81.get_effective_policy") {
        const std::string ppath = arg_str(args, "policy_path");
        if (ppath.empty()) {
          structured = "{\"ok\":false,\"code\":\"ERR_MISSING_ARG\",\"error\":\"missing required "
                       "argument: policy_path\",\"expected\":[\"policy_path\"]}";
        } else {
          std::vector<uint8_t> pbytes;
          if (!read_file_bytes(jail, ppath, pbytes)) {
            structured = "{\"ok\":false,\"valid\":false,\"code\":\"POLICY_IO_ERROR\",\"error\":"
                         "\"could not open policy file\"}";
          } else {
            std::string content(pbytes.begin(), pbytes.end());
            auto res = t81::axion::parse_policy(content);
            if (!res) {
              structured =
                  "{\"ok\":false,\"valid\":false,\"code\":\"POLICY_PARSE_ERROR\",\"error\":\"" +
                  json_escape_mcp(res.error()) +
                  "\",\"hint\":\"use valid .apl clauses such as (tier 1), (allowed-tensor-hashes "
                  "[...]), (require-axion-event (reason \\\"...\\\"))\"}";
            } else if (name == "t81.policy_validate") {
              structured =
                  "{\"ok\":true,\"valid\":true,\"tier\":" + std::to_string(res.value().tier) + "}";
            } else if (name == "t81.get_effective_policy") {
              const std::string action_type = arg_str(args, "action_type");
              const std::string floor = resolve_floor(content, action_type);
              structured = "{\"ok\":true,\"policy_hash\":\"" + sha3_512_hex(pbytes) +
                           "\",\"action_type\":\"" + json_escape_mcp(action_type) +
                           "\",\"policy_floor\":\"" + floor + "\",\"allowed_hash_count\":" +
                           std::to_string(policy_allowed_hash_count(res.value())) + "}";
            } else {
              const std::string mhash = arg_str(args, "model_hash");
              if (mhash.empty()) {
                structured = "{\"ok\":false,\"error\":\"missing required argument: "
                             "model_hash\",\"expected\":[\"policy_path\",\"model_hash\"]}";
              } else {
                const bool allowed = policy_admits_hash(res.value(), mhash);
                structured = std::string("{\"ok\":") + (allowed ? "true" : "false") +
                             ",\"admitted\":" + (allowed ? "true" : "false") + "}";
              }
            }
          }
        }
      } else if (name == "t81.gate_check") {
        const std::string apath = arg_str(args, "artifact_path");
        const std::string ppath = arg_str(args, "policy_path");
        const std::string action_type = arg_str(args, "action_type");
        const std::string req_mode = arg_str(args, "mode");
        const std::string advisory_id = arg_str(args, "advisory_id");
        const std::string expected_manifest = arg_str(args, "expected_manifest_sha3_512");
        std::vector<uint8_t> abytes, pbytes;
        if (apath.empty() || ppath.empty()) {
          structured = "{\"ok\":false,\"code\":\"ERR_MISSING_ARG\",\"decision\":\"DENY\","
                       "\"blocked\":true,\"error\":\"missing required arguments\","
                       "\"expected\":[\"artifact_path\",\"policy_path\"]}";
        } else if (!req_mode.empty() && mode_rank(req_mode) < 0) {
          structured = "{\"ok\":false,\"code\":\"ERR_INVALID_ARG\",\"decision\":\"DENY\","
                       "\"blocked\":true,\"error\":\"invalid mode: expected observe-only, warn, "
                       "or fail-closed\"}";
        } else if (!read_file_bytes(jail, apath, abytes) || !read_file_bytes(jail, ppath, pbytes)) {
          structured = "{\"ok\":false,\"decision\":\"DENY\",\"blocked\":true,\"error\":\"missing "
                       "artifact or policy file\"}";
        } else {
          std::string content(pbytes.begin(), pbytes.end());
          auto res = t81::axion::parse_policy(content);
          if (!res) {
            structured = "{\"ok\":false,\"decision\":\"DENY\",\"policy_floor\":\"fail-closed\","
                         "\"mode_applied\":\"fail-closed\",\"downgrade_attempt_blocked\":false,"
                         "\"blocked\":true,\"error\":\"" +
                         json_escape_mcp(res.error()) + "\"}";
          } else {
            const std::string asha = sha3_512_hex(abytes);
            const std::string psha = sha3_512_hex(pbytes);
            const std::string floor = resolve_floor(content, action_type);
            std::string eff = floor;
            bool downgrade_blocked = false;
            if (mode_rank(req_mode) >= 0) {
              if (mode_rank(req_mode) < mode_rank(floor)) {
                downgrade_blocked = true;
              } else {
                eff = req_mode;
              }
            }
            const int adv_trit = evaluate_advisory_trit(content, advisory_id);
            const bool manifest_ok = expected_manifest.empty() || (expected_manifest == asha);
            fs::path artifact_canon;
            PathCapResult path_cap;
            if (jail.resolve(apath, artifact_canon)) {
              path_cap = evaluate_path_capability(content, jail, artifact_canon);
            }
            const bool path_denied = (path_cap.verdict == PathCapVerdict::Deny);
            const bool path_deferred = (path_cap.verdict == PathCapVerdict::Defer);
            const bool path_allowed = (path_cap.verdict == PathCapVerdict::Allow);
            const bool hash_allowed = policy_admits_hash(res.value(), asha);
            const bool path_or_hash_admitted = path_allowed || hash_allowed;
            const bool admitted = (adv_trit == 1) && manifest_ok && !path_denied &&
                                  !path_deferred && path_or_hash_admitted;
            const bool blocked = (!admitted && eff == "fail-closed") || (adv_trit <= 0) ||
                                 !manifest_ok || path_denied || path_deferred;
            const std::string decision = (adv_trit == -1) ? "DENY"
                                         : !manifest_ok   ? "DENY"
                                         : path_denied    ? "DENY"
                                         : (!path_deferred && !path_or_hash_admitted)
                                             ? (eff == "warn" ? "WARN" : "DENY")
                                         : (adv_trit == 0) ? "DEFER"
                                         : path_deferred   ? "DEFER"
                                                           : "ALLOW";
            const std::string code =
                (adv_trit == -1) ? "ERR_KEV_ADVISORY_BLOCKED"
                : !manifest_ok   ? "ERR_MANIFEST_DIGEST_MISMATCH"
                : path_denied    ? "ERR_POLICY_PATH_DENIED"
                : (!path_deferred && !path_or_hash_admitted)
                    ? ((path_cap.has_allow_rules && policy_allowed_hash_count(res.value()) == 0)
                           ? "ERR_POLICY_PATH_DENIED"
                           : "ERR_POLICY_HASH_DENIED")
                : (adv_trit == 0) ? "DEFER_ADVISORY_REVIEW"
                : path_deferred   ? "DEFER_POLICY_PATH_REVIEW"
                                  : "OK";
            const int gate_trit = (adv_trit == -1)                             ? -1
                                  : !manifest_ok                               ? -1
                                  : path_denied                                ? -1
                                  : (!path_deferred && !path_or_hash_admitted) ? -1
                                  : (adv_trit == 0)                            ? 0
                                  : path_deferred                              ? 0
                                                                               : 1;
            structured =
                std::string("{\"ok\":") + (blocked ? "false" : "true") +
                ",\"trit\":" + std::to_string(gate_trit) + ",\"code\":\"" + code +
                "\",\"decision\":\"" + decision + "\",\"policy_floor\":\"" + floor +
                "\",\"mode_applied\":\"" + eff +
                "\",\"downgrade_attempt_blocked\":" + (downgrade_blocked ? "true" : "false") +
                ",\"blocked\":" + (blocked ? "true" : "false") + ",\"artifact_sha3_512\":\"" +
                asha + "\",\"policy_hash\":\"" + psha + "\"";
            if (!path_cap.matched_rule.empty()) {
              structured += ",\"matched_path_rule\":\"" + json_escape_mcp(path_cap.matched_rule) +
                            "\",\"relative_path\":\"" + json_escape_mcp(path_cap.rel_path) + "\"";
            }
            structured += "}";
          }
        }
      } else if (name == "t81.canonfs_fsck") {
        const std::string croot = arg_str(args, "canonfs_root");
        fs::path canon_root;
        if (croot.empty()) {
          structured = "{\"ok\":false,\"error\":\"missing required argument: "
                       "canonfs_root\",\"expected\":[\"canonfs_root\"]}";
        } else if (!jail.resolve(croot, canon_root)) {
          structured = io_failure_json(jail, "path is outside the MCP filesystem root");
        } else {
          std::ostringstream cap;
          std::streambuf* old_buf = std::cout.rdbuf(cap.rdbuf());
          const int rc = run_canonfs_fsck_json(canon_root.string());
          std::cout.rdbuf(old_buf);
          std::string raw = cap.str();
          if (!raw.empty() && raw.front() == '{') {
            std::string compact;
            compact.reserve(raw.size());
            for (char ch : raw) {
              if (ch != '\n' && ch != '\r') compact.push_back(ch);
            }
            structured = compact;
          } else {
            structured = std::string("{\"ok\":") + (rc == 0 ? "true" : "false") + "}";
          }
        }
      } else if (name == "t81.determinism_hash") {
        const std::string fpath = arg_str(args, "path");
        std::vector<uint8_t> bytes;
        if (fpath.empty()) {
          structured = "{\"ok\":false,\"error\":\"missing required argument: "
                       "path\",\"expected\":[\"path\"]}";
        } else if (!read_file_bytes(jail, fpath, bytes)) {
          structured = io_failure_json(jail, "could not open file");
        } else {
          structured = "{\"ok\":true,\"sha3_512\":\"" + sha3_512_hex(bytes) + "\"}";
        }
      } else if (name == "t81.session_bootstrap") {
        const std::string root_arg = arg_str(args, "repo_root");
        fs::path root;
        const fs::path requested = root_arg.empty() ? fs::path(".") : fs::path(root_arg);
        if (!jail.resolve(requested, root)) {
          structured = io_failure_json(jail, "path is outside the MCP filesystem root");
        } else {
          std::string git_ref;
          const std::string head_sha = read_git_head_sha(jail, root, git_ref);
          const fs::path lock_path = root / "docs" / "governance" / "PUBLIC_API_LOCK.json";
          const fs::path reg_path =
              root / "docs" / "governance" / "DETERMINISM_SURFACE_REGISTRY.md";
          std::vector<uint8_t> lock_bytes;
          const bool lock_ok = read_file_bytes(jail, lock_path, lock_bytes);
          fs::path reg_canon;
          std::error_code reg_ec;
          const bool reg_ok =
              jail.resolve(reg_path, reg_canon) && fs::is_regular_file(reg_canon, reg_ec);
          const fs::path policy_path = root / "axion_root.apl";
          std::vector<uint8_t> policy_bytes;
          const bool policy_ok = read_file_bytes(jail, policy_path, policy_bytes);
          const fs::path ledger_path = root / ".t81_receipt_ledger";
          fs::path ledger_canon;
          std::error_code ledger_ec;
          const bool ledger_ok = jail.resolve(ledger_path, ledger_canon) &&
                                 fs::is_directory(ledger_canon / "objects", ledger_ec) &&
                                 !ledger_ec;
          int pending_quarantines = 0;
          if (ledger_ok) {
            const auto ledger_info = inspect_receipt_ledger_readonly(ledger_canon);
            pending_quarantines = ledger_info.pending_quarantines;
          }
          structured =
              std::string("{\"ok\":true,\"version\":\"") + T81_VERSION_STR + "\",\"repo_root\":\"" +
              json_escape_mcp(root.string()) + "\",\"git_ref\":\"" + json_escape_mcp(git_ref) +
              "\",\"git_head_sha\":\"" + json_escape_mcp(head_sha) +
              "\",\"public_api_lock_present\":" + (lock_ok ? "true" : "false") +
              ",\"public_api_lock_sha3_512\":\"" + (lock_ok ? sha3_512_hex(lock_bytes) : "") +
              "\",\"determinism_registry_present\":" + (reg_ok ? "true" : "false") +
              ",\"axion_policy_present\":" + (policy_ok ? "true" : "false") +
              ",\"axion_policy_path\":\"" + (policy_ok ? "axion_root.apl" : "") +
              "\",\"axion_policy_sha3_512\":\"" + (policy_ok ? sha3_512_hex(policy_bytes) : "") +
              "\",\"receipt_ledger_present\":" + (ledger_ok ? "true" : "false") +
              ",\"pending_quarantines\":" + std::to_string(pending_quarantines) +
              ",\"native_mcp_tools\":17,\"capabilities\":" + detect_host_capabilities_json() + "}";
        }
      } else if (name == "t81.tx_begin") {
        const std::string tpath = arg_str(args, "target_path");
        const auto tpaths_it = args.obj.find("target_paths");
        const bool has_target_paths =
            (tpaths_it != args.obj.end() && tpaths_it->second.kind == JsonNode::Kind::Array);
        const std::string bdir = arg_str(args, "backup_dir");
        const std::string req_agent = arg_str(args, "agent_id");
        const std::string agent_id = req_agent.empty() ? "default" : req_agent;
        const bool isolated = arg_bool(args, "isolated", false);

        if ((!has_target_paths && tpath.empty()) || bdir.empty()) {
          structured = "{\"ok\":false,\"trit\":-1,\"error\":\"missing required "
                       "arguments\",\"expected\":[\"target_path\",\"backup_dir\"]}";
        } else if (has_target_paths) {
          fs::path backup_root;
          if (tpaths_it->second.arr.empty()) {
            structured = "{\"ok\":false,\"trit\":-1,\"code\":\"ERR_EMPTY_TX_GROUP\","
                         "\"error\":\"target_paths array must be non-empty\"}";
          } else if (!jail.resolve(bdir, backup_root)) {
            structured = io_failure_json(jail, "path is outside the MCP filesystem root");
          } else {
            std::vector<std::string> req_paths;
            req_paths.reserve(tpaths_it->second.arr.size());
            bool bad_elem = false;
            for (const auto& elem : tpaths_it->second.arr) {
              if (elem.kind != JsonNode::Kind::String || elem.str.empty()) {
                bad_elem = true;
                break;
              }
              req_paths.push_back(elem.str);
            }
            if (bad_elem) {
              structured = "{\"ok\":false,\"trit\":-1,\"code\":\"ERR_INVALID_TX_GROUP\","
                           "\"error\":\"every entry in target_paths must be a non-empty string\"}";
            } else {
              std::error_code ec;
              fs::create_directories(backup_root, ec);
              const std::string tx_id = "tx-" + std::to_string(++tx_counter);
              std::vector<TxEntry> entries;
              entries.reserve(req_paths.size());
              std::unordered_set<std::string> seen_canon;
              std::string fail_json;
              for (size_t idx = 0; idx < req_paths.size(); ++idx) {
                fs::path target_canon;
                std::vector<uint8_t> bytes;
                if (!jail.resolve(req_paths[idx], target_canon)) {
                  fail_json = io_failure_json(jail, "path is outside the MCP filesystem root");
                  break;
                }
                if (!seen_canon.insert(target_canon.string()).second) {
                  fail_json = "{\"ok\":false,\"trit\":-1,\"code\":\"ERR_DUPLICATE_TX_TARGET\","
                              "\"error\":\"duplicate target path in target_paths\"}";
                  break;
                }
                if (!read_file_bytes(jail, target_canon, bytes)) {
                  fail_json = io_failure_json(jail, "could not read target_path");
                  break;
                }
                const fs::path bpath = backup_root / (tx_id + "_" + std::to_string(idx) + ".bak");
                const fs::path spath =
                    isolated ? (backup_root / (tx_id + "_" + std::to_string(idx) + ".stage"))
                             : fs::path{};
                if (ec || !write_file_bytes(jail, bpath, bytes) ||
                    (isolated && !write_file_bytes(jail, spath, bytes))) {
                  std::error_code rec;
                  fs::remove(bpath, rec);
                  if (isolated && !spath.empty()) fs::remove(spath, rec);
                  fail_json = io_failure_json(jail, "could not write transaction backup");
                  break;
                }
                entries.push_back(TxEntry{target_canon, bpath, spath, sha3_512_hex(bytes)});
              }
              if (!fail_json.empty()) {
                for (const auto& e : entries) {
                  std::error_code rec;
                  fs::remove(e.backup_path, rec);
                  if (isolated && !e.staging_path.empty()) fs::remove(e.staging_path, rec);
                }
                structured = fail_json;
              } else {
                std::vector<std::string> digest_lines;
                digest_lines.reserve(entries.size());
                for (const auto& e : entries) {
                  digest_lines.push_back(jail.relative_posix(e.target_path) + "|" +
                                         e.before_sha3_512);
                }
                std::sort(digest_lines.begin(), digest_lines.end());
                std::string concat;
                for (const auto& dl : digest_lines) concat += dl + "\n";
                const std::string group_before_sha =
                    sha3_512_hex(std::vector<uint8_t>(concat.begin(), concat.end()));
                ActiveTx tx;
                tx.tx_id = tx_id;
                tx.agent_id = agent_id;
                tx.target_path = entries.front().target_path;
                tx.backup_path = entries.front().backup_path;
                tx.staging_path = entries.front().staging_path;
                tx.before_sha3_512 = group_before_sha;
                tx.isolated = isolated;
                tx.is_group = true;
                tx.entries = entries;
                active_txs[tx_id] = std::move(tx);

                structured = "{\"ok\":true,\"trit\":0,\"tx_id\":\"" + tx_id + "\",\"agent_id\":\"" +
                             json_escape_mcp(agent_id) +
                             "\",\"isolated\":" + (isolated ? "true" : "false") +
                             ",\"group\":true,\"file_count\":" + std::to_string(entries.size()) +
                             ",\"before_sha3_512\":\"" + group_before_sha + "\",\"entries\":[";
                for (size_t idx = 0; idx < entries.size(); ++idx) {
                  if (idx > 0) structured += ",";
                  structured += "{\"target_path\":\"" +
                                json_escape_mcp(entries[idx].target_path.string()) +
                                "\",\"relative_path\":\"" +
                                json_escape_mcp(jail.relative_posix(entries[idx].target_path)) +
                                "\",\"before_sha3_512\":\"" + entries[idx].before_sha3_512 +
                                "\",\"backup_path\":\"" +
                                json_escape_mcp(entries[idx].backup_path.string()) + "\"";
                  if (isolated) {
                    structured += ",\"staging_path\":\"" +
                                  json_escape_mcp(entries[idx].staging_path.string()) + "\"";
                  }
                  structured += "}";
                }
                structured += "]}";
              }
            }
          }
        } else {
          std::vector<uint8_t> bytes;
          if (!read_file_bytes(jail, tpath, bytes)) {
            structured = io_failure_json(jail, "could not read target_path");
          } else {
            fs::path target_canon;
            fs::path backup_root;
            if (!jail.resolve(tpath, target_canon) || !jail.resolve(bdir, backup_root)) {
              structured = io_failure_json(jail, "path is outside the MCP filesystem root");
            } else {
              std::error_code ec;
              fs::create_directories(backup_root, ec);
              const std::string tx_id = "tx-" + std::to_string(++tx_counter);
              const fs::path bpath = backup_root / (tx_id + ".bak");
              const fs::path spath = isolated ? (backup_root / (tx_id + ".stage")) : fs::path{};
              if (ec || !write_file_bytes(jail, bpath, bytes) ||
                  (isolated && !write_file_bytes(jail, spath, bytes))) {
                structured = io_failure_json(jail, "could not write transaction backup");
              } else {
                const std::string before_sha = sha3_512_hex(bytes);
                ActiveTx tx;
                tx.tx_id = tx_id;
                tx.agent_id = agent_id;
                tx.target_path = target_canon;
                tx.backup_path = bpath;
                tx.staging_path = spath;
                tx.before_sha3_512 = before_sha;
                tx.isolated = isolated;
                tx.is_group = false;
                tx.entries.push_back(TxEntry{target_canon, bpath, spath, before_sha});
                active_txs[tx_id] = std::move(tx);
                structured = "{\"ok\":true,\"trit\":0,\"tx_id\":\"" + tx_id + "\",\"agent_id\":\"" +
                             json_escape_mcp(agent_id) +
                             "\",\"isolated\":" + (isolated ? "true" : "false") +
                             ",\"before_sha3_512\":\"" + before_sha + "\",\"backup_path\":\"" +
                             json_escape_mcp(bpath.string()) + "\"";
                if (isolated) {
                  structured += ",\"staging_path\":\"" + json_escape_mcp(spath.string()) + "\"";
                }
                structured += "}";
              }
            }
          }
        }
      } else if (name == "t81.tx_abort") {
        const std::string tx_id = arg_str(args, "tx_id");
        auto it = active_txs.find(tx_id);
        if (it == active_txs.end()) {
          structured = "{\"ok\":false,\"trit\":-1,\"error\":\"unknown or closed tx_id\"}";
        } else {
          const ActiveTx tx = it->second;
          std::vector<std::vector<uint8_t>> verified_backups;
          verified_backups.reserve(tx.entries.size());
          bool backup_ok = true;
          for (const auto& entry : tx.entries) {
            std::vector<uint8_t> bbytes;
            if (!read_file_bytes(jail, entry.backup_path, bbytes) ||
                sha3_512_hex(bbytes) != entry.before_sha3_512) {
              backup_ok = false;
              break;
            }
            verified_backups.push_back(std::move(bbytes));
          }
          if (!backup_ok) {
            structured = "{\"ok\":false,\"trit\":-1,\"error\":\"backup integrity verification "
                         "failed (SHA3-512 mismatch)\"}";
          } else {
            bool restore_ok = true;
            if (!tx.isolated) {
              for (size_t idx = 0; idx < tx.entries.size(); ++idx) {
                if (!write_file_bytes_atomic(jail, tx.entries[idx].target_path,
                                             verified_backups[idx])) {
                  restore_ok = false;
                  break;
                }
              }
            }
            if (!restore_ok) {
              structured = "{\"ok\":false,\"trit\":-1,\"error\":\"failed restoring target_path\"}";
            } else {
              std::error_code ec;
              for (const auto& entry : tx.entries) {
                fs::remove(entry.backup_path, ec);
                if (tx.isolated && !entry.staging_path.empty()) {
                  fs::remove(entry.staging_path, ec);
                }
              }
              const std::string restored_sha = tx.before_sha3_512;
              const std::string aid = tx.agent_id;
              const bool was_group = tx.is_group;
              const size_t nfiles = tx.entries.size();
              active_txs.erase(it);
              structured = "{\"ok\":true,\"trit\":-1,\"tx_id\":\"" + tx_id + "\",\"agent_id\":\"" +
                           json_escape_mcp(aid) + "\",\"aborted\":true,\"restored_sha3_512\":\"" +
                           restored_sha + "\"";
              if (was_group) {
                structured += ",\"group\":true,\"file_count\":" + std::to_string(nfiles);
              }
              structured += "}";
            }
          }
        }
      } else if (name == "t81.tx_commit") {
        const std::string tx_id = arg_str(args, "tx_id");
        const std::string ppath = arg_str(args, "policy_path");
        const std::string req_agent = arg_str(args, "agent_id");
        const std::string expected_parent = arg_str(args, "expected_parent_sha3_512");
        const std::string expected_parent_rec = arg_str(args, "expected_parent_receipt");
        const std::string canonfs_root_arg = arg_str(args, "canonfs_root");
        const std::string sbdr_path_arg = arg_str(args, "sbdr_path");
        const std::string bc_hex_arg = arg_str(args, "bytecode_hex");
        int64_t max_abs_err = 0;
        const bool max_abs_err_valid = arg_int64_strict(args, "max_abs_err", max_abs_err, 0);
        int64_t fallback_cnt = 0;
        const bool fallback_cnt_valid =
            arg_int64_strict(args, "dualrail_fallback_count", fallback_cnt, 0);
        const bool repeat_ok = arg_bool(args, "repeat_sha3_identical", true);
        const bool req_auto_abort = arg_bool(args, "auto_abort_on_deny", false);
        const std::string advisory_id = arg_str(args, "advisory_id");
        const std::string expected_manifest = arg_str(args, "expected_manifest_sha3_512");
        const std::string src_plane_arg = arg_str(args, "source_plane");
        const std::string dst_plane_arg = arg_str(args, "target_plane");
        const std::string trans_kind_arg = arg_str(args, "transition_kind");
        const std::string repro_arg = arg_str(args, "reproducibility_class");
        const bool hybrid_reconciled = arg_bool(args, "hybrid_reconciled", false);
        int64_t hybrid_verdict_trit = 1;
        const bool hybrid_trit_valid =
            arg_int64_strict(args, "hybrid_verdict_trit", hybrid_verdict_trit, 1);
        const std::string state_a_ref_arg = arg_str(args, "state_a_ref");
        const std::string source_plane = src_plane_arg.empty() ? "deterministic" : src_plane_arg;
        const std::string target_plane = dst_plane_arg.empty() ? "deterministic" : dst_plane_arg;
        const std::string transition_kind =
            trans_kind_arg.empty()
                ? (source_plane == target_plane ? "execution_path" : "transition_path")
                : trans_kind_arg;
        auto cleanup_tx_files = [&](const ActiveTx& tx_obj) -> bool {
          if (!tx_obj.isolated) {
            std::vector<std::vector<uint8_t>> verified_backups;
            verified_backups.reserve(tx_obj.entries.size());
            for (const auto& entry : tx_obj.entries) {
              std::vector<uint8_t> bbytes;
              if (!read_file_bytes(jail, entry.backup_path, bbytes) ||
                  sha3_512_hex(bbytes) != entry.before_sha3_512) {
                return false;
              }
              verified_backups.push_back(std::move(bbytes));
            }
            for (size_t idx = 0; idx < tx_obj.entries.size(); ++idx) {
              if (!write_file_bytes_atomic(jail, tx_obj.entries[idx].target_path,
                                           verified_backups[idx])) {
                return false;
              }
            }
          }
          std::error_code ec;
          for (const auto& entry : tx_obj.entries) {
            fs::remove(entry.backup_path, ec);
            if (tx_obj.isolated && !entry.staging_path.empty()) {
              fs::remove(entry.staging_path, ec);
            }
          }
          return true;
        };
        auto it = active_txs.find(tx_id);
        if (it == active_txs.end()) {
          structured = "{\"ok\":false,\"trit\":-1,\"error\":\"unknown or closed tx_id\"}";
        } else if (ppath.empty()) {
          structured = "{\"ok\":false,\"trit\":-1,\"committed\":false,\"tx_id\":\"" + tx_id +
                       "\",\"error\":\"missing required argument: policy_path\"}";
        } else if (!req_agent.empty() && req_agent != it->second.agent_id) {
          const ActiveTx tx = it->second;
          const bool do_auto_abort = req_auto_abort || tx.isolated;
          bool auto_aborted = false;
          if (do_auto_abort && cleanup_tx_files(tx)) {
            active_txs.erase(it);
            auto_aborted = true;
          }
          structured = "{\"ok\":false,\"trit\":-1,\"committed\":false,\"auto_aborted\":" +
                       std::string(auto_aborted ? "true" : "false") + ",\"tx_id\":\"" + tx_id +
                       "\",\"agent_id\":\"" + json_escape_mcp(tx.agent_id) +
                       "\",\"code\":\"ERR_AGENT_MISMATCH\",\"error\":\"agent_id does not own "
                       "transaction\"}";
        } else {
          const ActiveTx tx = it->second;
          const bool do_auto_abort = req_auto_abort || tx.isolated;
          std::vector<std::vector<uint8_t>> after_bytes_list;
          std::vector<std::vector<uint8_t>> live_bytes_list;
          std::vector<std::string> after_shas;
          std::vector<std::string> live_shas;
          after_bytes_list.reserve(tx.entries.size());
          live_bytes_list.reserve(tx.entries.size());
          after_shas.reserve(tx.entries.size());
          live_shas.reserve(tx.entries.size());
          bool read_after_ok = true;
          bool read_live_ok = true;
          for (const auto& entry : tx.entries) {
            const fs::path candidate_path = tx.isolated ? entry.staging_path : entry.target_path;
            std::vector<uint8_t> ab, lb;
            if (!read_file_bytes(jail, candidate_path, ab)) {
              read_after_ok = false;
              break;
            }
            if (!read_file_bytes(jail, entry.target_path, lb)) {
              read_live_ok = false;
              break;
            }
            after_shas.push_back(sha3_512_hex(ab));
            live_shas.push_back(sha3_512_hex(lb));
            after_bytes_list.push_back(std::move(ab));
            live_bytes_list.push_back(std::move(lb));
          }
          if (!read_after_ok) {
            structured =
                "{\"ok\":false,\"trit\":-1,\"error\":\"could not read mutated target_path\"}";
          } else if (!read_live_ok) {
            structured = "{\"ok\":false,\"trit\":-1,\"error\":\"could not read live target_path\"}";
          } else {
            auto compute_aggregate_sha = [&](const std::vector<std::string>& shas) -> std::string {
              if (!tx.is_group) return shas.front();
              std::vector<std::string> lines;
              lines.reserve(tx.entries.size());
              for (size_t idx = 0; idx < tx.entries.size(); ++idx) {
                lines.push_back(jail.relative_posix(tx.entries[idx].target_path) + "|" + shas[idx]);
              }
              std::sort(lines.begin(), lines.end());
              std::string concat;
              for (const auto& l : lines) concat += l + "\n";
              return sha3_512_hex(std::vector<uint8_t>(concat.begin(), concat.end()));
            };
            const std::string after_sha = compute_aggregate_sha(after_shas);
            const std::string live_sha = compute_aggregate_sha(live_shas);
            bool policy_ok = true;
            bool is_deferred = false;
            std::string deny_code;
            std::string policy_err;
            std::string matched_path_rule;
            std::string matched_rel_path;
            std::string parsed_policy_sha;
            std::string sbdr_sha;
            std::string vm_exec_receipt;
            std::string vm_program_sha;
            uint64_t vm_skipped_blocks = 0;
            bool vm_repeat_verified = false;
            auto valid_plane = [](const std::string& p) {
              return p == "deterministic" || p == "stochastic" || p == "hybrid";
            };

            bool touches_immutable_root = false;
            bool has_tx_conflict = false;
            bool stale_read_set = false;
            std::string stale_read_path;
            for (size_t idx = 0; idx < tx.entries.size(); ++idx) {
              if (tx.entries[idx].target_path.filename() == "axion_root.apl") {
                touches_immutable_root = true;
              }
              if (tx.isolated && live_shas[idx] != tx.entries[idx].before_sha3_512) {
                has_tx_conflict = true;
              }
            }
            const auto er_it = args.obj.find("expected_read_hashes");
            if (er_it != args.obj.end() && er_it->second.kind == JsonNode::Kind::Object) {
              for (const auto& [dep_path, dep_node] : er_it->second.obj) {
                if (dep_node.kind != JsonNode::Kind::String) {
                  stale_read_set = true;
                  stale_read_path = dep_path;
                  break;
                }
                std::vector<uint8_t> dep_bytes;
                if (!read_file_bytes(jail, dep_path, dep_bytes) ||
                    sha3_512_hex(dep_bytes) != dep_node.str) {
                  stale_read_set = true;
                  stale_read_path = dep_path;
                  break;
                }
              }
            }

            // Compute policy digest opportunistically for forensic receipts on early denials.
            {
              std::vector<uint8_t> early_pbytes;
              if (read_file_bytes(jail, ppath, early_pbytes)) {
                auto early_pres =
                    t81::axion::parse_policy(std::string(early_pbytes.begin(), early_pbytes.end()));
                if (early_pres.has_value()) {
                  parsed_policy_sha =
                      t81::provider::ProviderGovernor::compute_policy_sha3_512(early_pres.value());
                }
              }
            }

            if (touches_immutable_root) {
              policy_ok = false;
              deny_code = "ERR_IMMUTABLE_POLICY_ROOT";
              policy_err = "axion_root.apl is immutable regardless of supplied policy_path";
            } else if (stale_read_set) {
              policy_ok = false;
              deny_code = "ERR_STALE_READ_SET";
              policy_err = "read-set dependency changed since agent read it: " + stale_read_path;
            } else if (!valid_plane(source_plane) || !valid_plane(target_plane)) {
              policy_ok = false;
              deny_code = "ERR_PLANE_BYPASS_DENIED";
              policy_err = "invalid source_plane or target_plane";
            } else if (source_plane == "stochastic" && target_plane == "deterministic" &&
                       !hybrid_reconciled) {
              policy_ok = false;
              deny_code = "ERR_PLANE_BYPASS_DENIED";
              policy_err = "direct stochastic -> deterministic commit denied; hybrid "
                           "reconciliation required";
            } else if (!state_a_ref_arg.empty() && state_a_ref_arg != tx.before_sha3_512) {
              policy_ok = false;
              deny_code = "ERR_PLANE_BYPASS_DENIED";
              policy_err = "state_a_ref does not match pre-transition target_path SHA3-512";
            } else if (!hybrid_trit_valid || hybrid_verdict_trit < -1 || hybrid_verdict_trit > 1) {
              policy_ok = false;
              deny_code = "ERR_PLANE_BYPASS_DENIED";
              policy_err = "hybrid_verdict_trit must be in {-1, 0, +1}";
            } else if (hybrid_verdict_trit == -1) {
              policy_ok = false;
              deny_code = "ERR_PLANE_BYPASS_DENIED";
              policy_err = "hybrid reconciliation vetoed transition (trit=-1)";
            } else if (!max_abs_err_valid || !fallback_cnt_valid) {
              policy_ok = false;
              deny_code = "ERR_INVALID_BUDGET";
              policy_err = "capability budget arguments must be exact integers";
            } else if (has_tx_conflict) {
              policy_ok = false;
              deny_code = "ERR_TX_CONFLICT";
              policy_err = "stale transaction: target_path was committed by a peer; rebase on "
                           "current_sha3_512";
            } else if (!expected_parent.empty() && live_sha != expected_parent) {
              policy_ok = false;
              deny_code = "ERR_PARENT_RECEIPT_MISMATCH";
              policy_err = "expected_parent_sha3_512 does not match live target_path SHA3-512";
            } else if (!expected_parent_rec.empty() &&
                       (last_commit_receipts.find(tx.target_path.string()) ==
                            last_commit_receipts.end() ||
                        last_commit_receipts[tx.target_path.string()] != expected_parent_rec)) {
              policy_ok = false;
              deny_code = "ERR_PARENT_RECEIPT_MISMATCH";
              policy_err = "expected_parent_receipt does not match latest committed receipt";
            } else if (max_abs_err != 0) {
              policy_ok = false;
              deny_code = "ERR_BUDGET_MAX_ABS_ERR";
              policy_err = "capability budget violated: max_abs_err != 0";
            } else if (fallback_cnt != 0) {
              policy_ok = false;
              deny_code = "ERR_BUDGET_DUALRAIL_FALLBACK";
              policy_err = "capability budget violated: dualrail_fallback_count != 0";
            } else if (!repeat_ok) {
              policy_ok = false;
              deny_code = "ERR_BUDGET_REPEAT_DETERMINISM";
              policy_err = "capability budget violated: repeat_sha3_identical != true";
            } else {
              fs::path policy_canon;
              std::vector<uint8_t> pbytes;
              bool targets_policy_file = false;
              if (!jail.resolve(ppath, policy_canon) || !read_file_bytes(jail, ppath, pbytes)) {
                policy_ok = false;
                deny_code = "ERR_POLICY_READ";
                policy_err =
                    jail.last_error.empty() ? "could not read policy_path" : jail.last_error;
              } else {
                for (const auto& entry : tx.entries) {
                  if (policy_canon == entry.target_path) {
                    targets_policy_file = true;
                    break;
                  }
                }
              }
              if (policy_ok && targets_policy_file) {
                policy_ok = false;
                deny_code = "ERR_IMMUTABLE_POLICY_ROOT";
                policy_err = "policy_path is immutable and outside agent tx_commit write authority";
              } else if (policy_ok) {
                std::string ptext(pbytes.begin(), pbytes.end());
                auto pres = t81::axion::parse_policy(ptext);
                if (!pres) {
                  policy_ok = false;
                  deny_code = "ERR_POLICY_PARSE";
                  policy_err = pres.error();
                } else {
                  parsed_policy_sha =
                      t81::provider::ProviderGovernor::compute_policy_sha3_512(pres.value());
                  const int adv_trit = evaluate_advisory_trit(ptext, advisory_id);
                  if (adv_trit == -1) {
                    policy_ok = false;
                    deny_code = "ERR_KEV_ADVISORY_BLOCKED";
                    policy_err = "blocked by KEV/advisory policy clause: " + advisory_id;
                  } else if (!expected_manifest.empty() && expected_manifest != after_sha) {
                    policy_ok = false;
                    deny_code = "ERR_MANIFEST_DIGEST_MISMATCH";
                    policy_err =
                        "expected_manifest_sha3_512 does not match staged artifact SHA3-512";
                  } else {
                    // Evaluate path-scoped capability rules and hash allowlists across all entries.
                    // Worst-verdict lattice: Deny (-1) > Defer (0) > Allow (+1).
                    bool any_deny = false;
                    bool any_defer = false;
                    std::string first_deny_code;
                    std::string first_deny_err;
                    std::string first_deny_rule;
                    std::string first_deny_rel;
                    std::string first_defer_rule;
                    std::string first_defer_rel;
                    for (size_t idx = 0; idx < tx.entries.size(); ++idx) {
                      const auto pcap =
                          evaluate_path_capability(ptext, jail, tx.entries[idx].target_path);
                      if (pcap.verdict == PathCapVerdict::Deny) {
                        if (!any_deny) {
                          any_deny = true;
                          first_deny_code = "ERR_POLICY_PATH_DENIED";
                          first_deny_err = "path '" + pcap.rel_path + "' denied by policy rule (" +
                                           pcap.matched_rule + ")";
                          first_deny_rule = pcap.matched_rule;
                          first_deny_rel = pcap.rel_path;
                        }
                      } else if (pcap.verdict == PathCapVerdict::Defer) {
                        if (!any_defer) {
                          any_defer = true;
                          first_defer_rule = pcap.matched_rule;
                          first_defer_rel = pcap.rel_path;
                        }
                      } else if (pcap.verdict == PathCapVerdict::Allow) {
                        if (matched_path_rule.empty()) {
                          matched_path_rule = pcap.matched_rule;
                          matched_rel_path = pcap.rel_path;
                        }
                      } else {
                        // No explicit path rule matched; require hash allowlist admission
                        // unless hybrid reconciliation explicitly abstained (trit=0).
                        if (hybrid_verdict_trit != 0 &&
                            !policy_admits_hash(pres.value(), after_shas[idx])) {
                          if (!any_deny) {
                            any_deny = true;
                            if (pcap.has_allow_rules &&
                                policy_allowed_hash_count(pres.value()) == 0) {
                              first_deny_code = "ERR_POLICY_PATH_DENIED";
                              first_deny_err = "path '" + pcap.rel_path +
                                               "' not admitted by any allow-path policy rule";
                              first_deny_rel = pcap.rel_path;
                            } else {
                              first_deny_code = "ERR_POLICY_HASH_DENIED";
                              first_deny_err =
                                  "mutated target_path SHA3-512 denied by policy; call "
                                  "t81.tx_abort to restore";
                              first_deny_rel = pcap.rel_path;
                            }
                          }
                        }
                      }
                    }
                    if (any_deny) {
                      policy_ok = false;
                      deny_code = first_deny_code;
                      policy_err = first_deny_err;
                      matched_path_rule = first_deny_rule;
                      matched_rel_path = first_deny_rel;
                    } else if (hybrid_verdict_trit == 0) {
                      policy_ok = false;
                      is_deferred = true;
                      deny_code = "DEFER_HYBRID_ABSTAIN";
                      policy_err = "hybrid reconciliation abstained (trit=0); zero state mutation";
                    } else if (adv_trit == 0) {
                      policy_ok = false;
                      is_deferred = true;
                      deny_code = "DEFER_ADVISORY_REVIEW";
                      policy_err = "deferred by advisory review policy clause: " + advisory_id;
                    } else if (any_defer) {
                      policy_ok = false;
                      is_deferred = true;
                      deny_code = "DEFER_POLICY_PATH_REVIEW";
                      policy_err = "path '" + first_defer_rel +
                                   "' deferred for human review by policy rule (" +
                                   first_defer_rule + ")";
                      matched_path_rule = first_defer_rule;
                      matched_rel_path = first_defer_rel;
                    }
                  }
                  if (policy_ok && !canonfs_root_arg.empty()) {
                    fs::path canon_root;
                    if (!jail.resolve(canonfs_root_arg, canon_root)) {
                      policy_ok = false;
                      deny_code = "ERR_CANONFS_OUTSIDE_ROOT";
                      policy_err = "canonfs_root is outside MCP filesystem root";
                    } else {
                      std::ostringstream cap;
                      std::streambuf* old_buf = std::cout.rdbuf(cap.rdbuf());
                      const int rc = run_canonfs_fsck_json(canon_root.string());
                      std::cout.rdbuf(old_buf);
                      if (rc != 0) {
                        policy_ok = false;
                        deny_code = "ERR_CANONFS_FSCK_FAILED";
                        policy_err = "CanonFS integrity check failed (tampered store)";
                      }
                    }
                  }
                  if (policy_ok && !sbdr_path_arg.empty()) {
                    std::vector<uint8_t> sbytes;
                    if (!read_file_bytes(jail, sbdr_path_arg, sbytes)) {
                      policy_ok = false;
                      deny_code = "ERR_SBDR1T2D_READ";
                      policy_err = "could not read sbdr_path";
                    } else if (sbytes.size() >= 24 &&
                               std::memcmp(sbytes.data(), "SBDR1T2D", 8) == 0) {
                      uint64_t K64 = 0, N64 = 0;
                      std::memcpy(&K64, sbytes.data() + 8, sizeof(uint64_t));
                      std::memcpy(&N64, sbytes.data() + 16, sizeof(uint64_t));
                      if (K64 == 0 || N64 == 0 || K64 > 65536ULL || N64 > 65536ULL) {
                        policy_ok = false;
                        deny_code = "ERR_SBDR1T2D_INVALID";
                        policy_err = "invalid SBDR1T2D dimensions";
                      } else {
                        const uint64_t W64 = (K64 + 63ULL) / 64ULL;
                        const uint64_t total_words = N64 * W64;
                        const uint64_t mask_words = (total_words + 63ULL) / 64ULL;
                        const uint64_t header_bytes = 24ULL + mask_words * 8ULL;
                        if (mask_words > (sbytes.size() / 8ULL) || sbytes.size() < header_bytes) {
                          policy_ok = false;
                          deny_code = "ERR_SBDR1T2D_INVALID";
                          policy_err = "SBDR1T2D truncated or invalid block bitmap";
                        } else {
                          uint64_t active_blocks = 0;
                          bool bitmap_overflow = false;
                          for (uint64_t wi = 0; wi < mask_words; ++wi) {
                            uint64_t mw = 0;
                            std::memcpy(&mw, sbytes.data() + 24 + wi * 8ULL, sizeof(uint64_t));
                            if (wi + 1 == mask_words && (total_words % 64ULL) != 0) {
                              const uint64_t valid_mask = (1ULL << (total_words % 64ULL)) - 1ULL;
                              if ((mw & ~valid_mask) != 0ULL) {
                                bitmap_overflow = true;
                                break;
                              }
                            }
                            active_blocks += static_cast<uint64_t>(std::popcount(mw));
                          }
                          const uint64_t expected_size = header_bytes + active_blocks * 16ULL;
                          bool rail_ok = true;
                          if (!bitmap_overflow && active_blocks <= total_words &&
                              sbytes.size() == expected_size) {
                            for (uint64_t bi = 0; bi < active_blocks; ++bi) {
                              uint64_t wp = 0, wn = 0;
                              std::memcpy(&wp, sbytes.data() + header_bytes + bi * 16ULL, 8);
                              std::memcpy(&wn, sbytes.data() + header_bytes + bi * 16ULL + 8, 8);
                              if ((wp & wn) != 0ULL || (wp | wn) == 0ULL) {
                                rail_ok = false;
                                break;
                              }
                            }
                          } else {
                            rail_ok = false;
                          }
                          if (!rail_ok) {
                            policy_ok = false;
                            deny_code = "ERR_SBDR1T2D_INVALID";
                            policy_err = "SBDR1T2D bitmap or payload mismatch";
                          } else {
                            sbdr_sha = sha3_512_hex(sbytes);
                            vm_skipped_blocks += (total_words - active_blocks);
                            if (!policy_admits_hash(pres.value(), sbdr_sha)) {
                              policy_ok = false;
                              deny_code = "ERR_SBDR1T2D_POLICY_DENIED";
                              policy_err = "SBDR1T2D artifact SHA3-512 denied by policy";
                            }
                          }
                        }
                      }
                    } else if (sbytes.size() < 24 ||
                               std::memcmp(sbytes.data(), "SBDR1\0\0\0", 8) != 0) {
                      policy_ok = false;
                      deny_code = "ERR_SBDR1T2D_INVALID";
                      policy_err = "invalid SBDR1T2D header or non-zero K* flag";
                    } else {
                      uint64_t total_blocks = 0;
                      std::memcpy(&total_blocks, sbytes.data() + 8, sizeof(uint64_t));
                      const uint64_t mask_words = (total_blocks + 63ULL) / 64ULL;
                      const uint64_t header_and_mask_bytes = 16ULL + mask_words * sizeof(uint64_t);
                      if (total_blocks == 0 || mask_words > (sbytes.size() / sizeof(uint64_t)) ||
                          sbytes.size() < header_and_mask_bytes) {
                        policy_ok = false;
                        deny_code = "ERR_SBDR1T2D_INVALID";
                        policy_err = "SBDR1T2D truncated or invalid block bitmap";
                      } else {
                        uint64_t active_blocks = 0;
                        bool bitmap_overflow = false;
                        for (uint64_t wi = 0; wi < mask_words; ++wi) {
                          uint64_t mw = 0;
                          std::memcpy(&mw, sbytes.data() + 16 + wi * sizeof(uint64_t),
                                      sizeof(uint64_t));
                          if (wi + 1 == mask_words && (total_blocks % 64ULL) != 0) {
                            const uint64_t valid_mask = (1ULL << (total_blocks % 64ULL)) - 1ULL;
                            if ((mw & ~valid_mask) != 0) {
                              bitmap_overflow = true;
                              break;
                            }
                          }
                          active_blocks += static_cast<uint64_t>(std::popcount(mw));
                        }
                        const uint64_t expected_size =
                            header_and_mask_bytes + active_blocks * 16ULL;
                        bool rail_ok = true;
                        if (!bitmap_overflow && active_blocks <= total_blocks &&
                            sbytes.size() == expected_size) {
                          for (uint64_t bi = 0; bi < active_blocks; ++bi) {
                            uint64_t wp = 0, wn = 0;
                            std::memcpy(&wp, sbytes.data() + header_and_mask_bytes + bi * 16ULL, 8);
                            std::memcpy(&wn, sbytes.data() + header_and_mask_bytes + bi * 16ULL + 8,
                                        8);
                            if ((wp & wn) != 0ULL || (wp | wn) == 0ULL) {
                              rail_ok = false;
                              break;
                            }
                          }
                        } else {
                          rail_ok = false;
                        }
                        if (!rail_ok) {
                          policy_ok = false;
                          deny_code = "ERR_SBDR1T2D_INVALID";
                          policy_err = "SBDR1T2D bitmap or payload mismatch";
                        } else {
                          sbdr_sha = sha3_512_hex(sbytes);
                          vm_skipped_blocks += (total_blocks - active_blocks);
                          if (!policy_admits_hash(pres.value(), sbdr_sha)) {
                            policy_ok = false;
                            deny_code = "ERR_SBDR1T2D_POLICY_DENIED";
                            policy_err = "SBDR1T2D artifact SHA3-512 denied by policy";
                          }
                        }
                      }
                    }
                  }
                  const auto required_progs = extract_required_prog_hashes(ptext);
                  if (policy_ok && !required_progs.empty() && bc_hex_arg.empty()) {
                    policy_ok = false;
                    deny_code = "ERR_VM_PROGRAM_NOT_PINNED";
                    policy_err = "policy requires pinned bytecode_hex (require-prog-sha3-512)";
                  }
                  if (policy_ok && !bc_hex_arg.empty()) {
                    std::vector<uint8_t> raw_bc;
                    if (!decode_hex_bytes(bc_hex_arg, raw_bc) || raw_bc.empty()) {
                      policy_ok = false;
                      deny_code = "ERR_VM_INVALID_BYTECODE";
                      policy_err = "invalid bytecode_hex in tx_commit";
                    } else {
                      const std::string prog_sha = sha3_512_hex(raw_bc);
                      if (!required_progs.empty() &&
                          std::find(required_progs.begin(), required_progs.end(), prog_sha) ==
                              required_progs.end()) {
                        policy_ok = false;
                        deny_code = "ERR_VM_PROGRAM_NOT_PINNED";
                        policy_err = "bytecode_hex SHA3-512 is not pinned by policy "
                                     "(require-prog-sha3-512)";
                      } else {
                        t81::tisc::Program prog;
                        std::string dec_err;
                        if (!decode_tisc_program_payload(jail, raw_bc, prog, dec_err)) {
                          policy_ok = false;
                          deny_code = "ERR_VM_DECODE_FAILED";
                          policy_err = "TISC v1.9.0 bytecode decode failed";
                        } else {
                          const auto vr = verify_tisc_subgraph(prog);
                          if (!vr.ok) {
                            policy_ok = false;
                            deny_code = "ERR_VM_VERIFY_FAILED";
                            policy_err = "TISC subgraph verification failed: " + vr.verdict;
                          } else {
                            if (!sbdr_sha.empty() && prog.symbol_pool.empty()) {
                              prog.symbol_pool.push_back(sbdr_sha);
                            }
                            auto vm_policy = pres.value();
                            std::erase_if(vm_policy.axion_event_requirements, [](const auto& req) {
                              return req.reason.starts_with("require-prog-sha3-512:") ||
                                     req.reason.starts_with("allow-path:") ||
                                     req.reason.starts_with("defer-path:") ||
                                     req.reason.starts_with("deny-path:");
                            });
                            std::optional<fs::path> vm_canon_root;
                            {
                              std::error_code ec;
                              if (!canonfs_root_arg.empty()) {
                                fs::path cr;
                                if (jail.resolve(canonfs_root_arg, cr)) {
                                  vm_canon_root = cr;
                                }
                              } else if (program_uses_canonfs_opcodes(prog)) {
                                if (const char* env_c = std::getenv("T81_CANONFS_ROOT");
                                    env_c != nullptr && *env_c != '\0') {
                                  fs::path cr;
                                  if (!jail.resolve(std::string(env_c), cr)) {
                                    policy_ok = false;
                                    deny_code = "ERR_CANONFS_OUTSIDE_ROOT";
                                    policy_err = "T81_CANONFS_ROOT is outside MCP filesystem root";
                                  } else {
                                    std::ostringstream cap;
                                    std::streambuf* old_buf = std::cout.rdbuf(cap.rdbuf());
                                    const int rc = run_canonfs_fsck_json(cr.string());
                                    std::cout.rdbuf(old_buf);
                                    if (rc != 0) {
                                      policy_ok = false;
                                      deny_code = "ERR_CANONFS_FSCK_FAILED";
                                      policy_err =
                                          "CanonFS integrity check failed (tampered store)";
                                    } else {
                                      vm_canon_root = cr;
                                    }
                                  }
                                } else if (!jail.roots.empty()) {
                                  const fs::path def_croot = jail.roots.front() / ".t81_canonfs";
                                  const fs::file_status st = fs::symlink_status(def_croot, ec);
                                  const bool not_found =
                                      (st.type() == fs::file_type::not_found) ||
                                      (ec == std::errc::no_such_file_or_directory);
                                  if (!not_found) {
                                    fs::path cr;
                                    if (ec || fs::is_symlink(st) || !fs::is_directory(st) ||
                                        !jail.resolve(def_croot, cr)) {
                                      policy_ok = false;
                                      deny_code = "ERR_CANONFS_OUTSIDE_ROOT";
                                      policy_err =
                                          ".t81_canonfs must be a real directory inside MCP root";
                                    } else {
                                      std::ostringstream cap;
                                      std::streambuf* old_buf = std::cout.rdbuf(cap.rdbuf());
                                      const int rc = run_canonfs_fsck_json(cr.string());
                                      std::cout.rdbuf(old_buf);
                                      if (rc != 0) {
                                        policy_ok = false;
                                        deny_code = "ERR_CANONFS_FSCK_FAILED";
                                        policy_err =
                                            "CanonFS integrity check failed (tampered store)";
                                      } else {
                                        vm_canon_root = cr;
                                      }
                                    }
                                  }
                                }
                              }
                            }
                            std::string receipts[2];
                            for (int run_i = 0; run_i < 2 && policy_ok; ++run_i) {
                              t81::vm::internal::reset_dualrail_telemetry();
                              auto vm = t81::vm::make_interpreter_vm(
                                  std::make_unique<t81::axion::AIHookEngine>(
                                      std::make_unique<t81::axion::PolicyEngine>(vm_policy)));
                              if (vm_canon_root.has_value()) {
                                vm->set_canonfs_root(*vm_canon_root);
                              }
                              vm->load_program(prog);
                              const auto run_res = vm->run_to_halt();
                              const auto dr_tel = t81::vm::internal::dualrail_telemetry();
                              if (!run_res.has_value()) {
                                policy_ok = false;
                                deny_code = "ERR_VM_TRAP";
                                policy_err = std::string("T81VM trapped during tx_commit: ") +
                                             trap_name_str(run_res.error());
                              } else if (dr_tel.fallback_count != 0) {
                                policy_ok = false;
                                deny_code = "ERR_VM_DUALRAIL_FALLBACK";
                                policy_err = "T81VM dualrail_fallback_count != 0 during tx_commit";
                              } else {
                                if (run_i == 0) {
                                  vm_skipped_blocks += dr_tel.sparse128_blocks_skipped;
                                }
                                const std::string rec_in =
                                    prog_sha + "|HALT|0|" +
                                    std::to_string(vm->state().axion_log.size()) + "|" +
                                    std::to_string(dr_tel.fastpath_hits) + "|" +
                                    std::to_string(dr_tel.fallback_count);
                                receipts[run_i] = sha3_512_hex(
                                    std::vector<uint8_t>(rec_in.begin(), rec_in.end()));
                              }
                            }
                            if (policy_ok && receipts[0] != receipts[1]) {
                              policy_ok = false;
                              deny_code = "ERR_VM_REPEAT_MISMATCH";
                              policy_err = "T81VM repeat_sha3_identical failed during tx_commit";
                            } else if (policy_ok) {
                              vm_exec_receipt = receipts[0];
                              vm_program_sha = prog_sha;
                              vm_repeat_verified = true;
                            }
                          }
                        }
                      }
                    }
                  }
                }
              }
            }

            if (!policy_ok) {
              int verdict_trit = is_deferred ? 0 : -1;
              std::string verdict_str = is_deferred ? "Defer" : "Deny";
              // On trit=0 (Defer), deterministically freeze staged bytes in CanonFS quarantine
              // before cleaning up ephemeral staging files (0 orphans, 0 live mutations).
              std::string quarantine_ref_hex;
              bool quarantine_persist_failed = false;
              if (verdict_trit == 0) {
                std::string qmanifest = "{\"schema\":\"t81.quarantine.v1\",\"tx_id\":\"" +
                                        json_escape_mcp(tx_id) + "\",\"agent_id\":\"" +
                                        json_escape_mcp(tx.agent_id) + "\",\"code\":\"" +
                                        json_escape_mcp(deny_code) + "\",\"entries\":[";
                bool blobs_ok = true;
                for (size_t idx = 0; idx < tx.entries.size(); ++idx) {
                  std::string blob_ref;
                  if (!persist_quarantine_blob(after_bytes_list[idx].data(),
                                               after_bytes_list[idx].size(), blob_ref)) {
                    blobs_ok = false;
                    break;
                  }
                  if (idx > 0) qmanifest += ",";
                  qmanifest += "{\"relative_path\":\"" +
                               json_escape_mcp(jail.relative_posix(tx.entries[idx].target_path)) +
                               "\",\"before_sha3_512\":\"" + tx.entries[idx].before_sha3_512 +
                               "\",\"after_sha3_512\":\"" + after_shas[idx] +
                               "\",\"blob_canonfs_ref\":\"" + blob_ref +
                               "\",\"size_bytes\":" + std::to_string(after_bytes_list[idx].size()) +
                               "}";
                }
                qmanifest += "]";
                std::string adv_just = arg_str(args, "justification");
                if (adv_just.size() > 2048) adv_just.resize(2048);
                std::vector<std::string> adv_alts;
                const auto alt_it = args.obj.find("alternatives");
                if (alt_it != args.obj.end() && alt_it->second.kind == JsonNode::Kind::Array) {
                  for (const auto& item : alt_it->second.arr) {
                    if (adv_alts.size() >= 8) break;
                    if (item.kind == JsonNode::Kind::String && !item.str.empty()) {
                      std::string s = item.str;
                      if (s.size() > 512) s.resize(512);
                      adv_alts.push_back(std::move(s));
                    }
                  }
                }
                if (!adv_just.empty() || !adv_alts.empty()) {
                  qmanifest += ",\"agent_advisory\":{\"author_plane\":\"agent_advisory\","
                               "\"justification\":\"" +
                               json_escape_mcp(adv_just) + "\",\"alternatives\":[";
                  for (size_t ai = 0; ai < adv_alts.size(); ++ai) {
                    if (ai > 0) qmanifest += ",";
                    qmanifest += "\"" + json_escape_mcp(adv_alts[ai]) + "\"";
                  }
                  qmanifest += "]}";
                }
                qmanifest += "}";
                if (!blobs_ok || !persist_raw_ledger_object(
                                     fs::path{}, reinterpret_cast<const uint8_t*>(qmanifest.data()),
                                     qmanifest.size(), quarantine_ref_hex)) {
                  quarantine_persist_failed = true;
                  quarantine_ref_hex.clear();
                  verdict_trit = -1;
                  verdict_str = "Deny";
                  deny_code = "ERR_QUARANTINE_PERSIST_FAILED";
                  policy_err =
                      "failed persisting deferred candidate to CanonFS quarantine; staging "
                      "files retained for recovery (" +
                      policy_err + ")";
                }
              }

              bool auto_aborted = false;
              if (do_auto_abort && !quarantine_persist_failed && cleanup_tx_files(tx)) {
                active_txs.erase(it);
                auto_aborted = true;
              }

              // Seal a signed Ed25519 RFC-00D4 forensic receipt for -1 (Deny) and 0 (Defer).
              const auto prev_it = last_commit_receipts.find(tx.target_path.string());
              const std::string parent_receipt_ref =
                  (prev_it != last_commit_receipts.end()) ? prev_it->second : "";
              const std::string repro_class =
                  !repro_arg.empty() ? repro_arg : "external_probabilistic";
              const std::string meaning_json =
                  "{\"action_type\":\"mcp.tx_commit\",\"agent_id\":\"" +
                  json_escape_mcp(tx.agent_id) + "\",\"source_plane\":\"" +
                  json_escape_mcp(source_plane) + "\",\"target_path\":\"" +
                  json_escape_mcp(jail.relative_posix(tx.target_path)) + "\",\"target_plane\":\"" +
                  json_escape_mcp(target_plane) + "\",\"transition_kind\":\"" +
                  json_escape_mcp(transition_kind) + "\",\"tx_id\":\"" + json_escape_mcp(tx_id) +
                  "\"}";
              const std::string effective_rel = !matched_rel_path.empty()
                                                    ? matched_rel_path
                                                    : jail.relative_posix(tx.target_path);
              const std::string decision_reason_json = build_decision_reason_json(
                  deny_code, matched_path_rule, effective_rel, verdict_trit);
              const std::string evidence_json =
                  "{\"after_sha3_512\":\"" + after_sha + "\",\"before_sha3_512\":\"" +
                  tx.before_sha3_512 + "\",\"code\":\"" + json_escape_mcp(deny_code) +
                  "\",\"decision_reason\":" + decision_reason_json + ",\"error\":\"" +
                  json_escape_mcp(policy_err) + "\",\"parent_receipt_ref\":\"" +
                  json_escape_mcp(parent_receipt_ref) + "\",\"quarantine_canonfs_ref\":\"" +
                  quarantine_ref_hex + "\",\"reproducibility_class\":\"" +
                  json_escape_mcp(repro_class) + "\",\"state_a_ref\":\"" + tx.before_sha3_512 +
                  "\",\"state_c_ref\":null,\"transition_verdict_trit\":" +
                  std::to_string(verdict_trit) + "}";
              const std::string authority_json = "{\"policy_sha3_512\":\"" + parsed_policy_sha +
                                                 "\",\"verdict\":\"" + verdict_str + "\"}";
              std::string evidence_ref_hex;
              std::string sig_b64;
              std::string persist_code;
              std::string persist_err;
              const bool sealed_ok =
                  persist_and_sign_receipt(fs::path{}, meaning_json, evidence_json, authority_json,
                                           evidence_ref_hex, sig_b64, persist_code, persist_err);

              structured =
                  "{\"ok\":false,\"trit\":" + std::to_string(verdict_trit) +
                  ",\"transition_verdict_trit\":" + std::to_string(verdict_trit) +
                  ",\"verdict\":\"" + verdict_str + "\",\"committed\":false,\"auto_aborted\":" +
                  std::string(auto_aborted ? "true" : "false") + ",\"tx_id\":\"" + tx_id +
                  "\",\"agent_id\":\"" + json_escape_mcp(tx.agent_id) + "\",\"source_plane\":\"" +
                  json_escape_mcp(source_plane) + "\",\"target_plane\":\"" +
                  json_escape_mcp(target_plane) + "\",\"transition_kind\":\"" +
                  json_escape_mcp(transition_kind) + "\",\"state_a_ref\":\"" + tx.before_sha3_512 +
                  "\",\"state_c_ref\":null,\"code\":\"" + deny_code + "\",\"current_sha3_512\":\"" +
                  live_sha + "\",\"error\":\"" + json_escape_mcp(policy_err) + "\"";
              structured += ",\"decision_reason\":" + decision_reason_json;
              if (!matched_path_rule.empty()) {
                structured += ",\"matched_path_rule\":\"" + json_escape_mcp(matched_path_rule) +
                              "\",\"relative_path\":\"" + json_escape_mcp(matched_rel_path) + "\"";
              }
              if (!quarantine_ref_hex.empty()) {
                structured += ",\"quarantine_canonfs_ref\":\"" + quarantine_ref_hex + "\"";
              }
              if (sealed_ok) {
                structured += ",\"evidence_canonfs_ref\":\"" + evidence_ref_hex +
                              "\",\"receipt_canonfs_ref\":\"" + evidence_ref_hex +
                              "\",\"ed25519_signature_b64\":\"" + sig_b64 + "\"";
              }
              if (tx.is_group) {
                structured += ",\"group\":true,\"file_count\":" + std::to_string(tx.entries.size());
              }
              structured += "}";
            } else {
              const std::string before_sha = tx.before_sha3_512;
              const bool changed = (before_sha != after_sha);
              const auto prev_it = last_commit_receipts.find(tx.target_path.string());
              const std::string parent_receipt_ref =
                  (prev_it != last_commit_receipts.end()) ? prev_it->second : "";
              std::string receipt_in = before_sha + "|" + after_sha + "|" + tx.agent_id;
              if (!sbdr_sha.empty()) receipt_in += "|" + sbdr_sha;
              if (!vm_exec_receipt.empty()) receipt_in += "|" + vm_exec_receipt;
              const std::string commit_receipt =
                  sha3_512_hex(std::vector<uint8_t>(receipt_in.begin(), receipt_in.end()));

              const std::string policy_sha = parsed_policy_sha;
              const std::string repro_class =
                  !repro_arg.empty()
                      ? repro_arg
                      : (vm_repeat_verified ? "deterministic" : "external_probabilistic");
              const std::string meaning_json =
                  "{\"action_type\":\"mcp.tx_commit\",\"agent_id\":\"" +
                  json_escape_mcp(tx.agent_id) + "\",\"source_plane\":\"" +
                  json_escape_mcp(source_plane) + "\",\"target_plane\":\"" +
                  json_escape_mcp(target_plane) + "\",\"transition_kind\":\"" +
                  json_escape_mcp(transition_kind) + "\",\"tx_id\":\"" + json_escape_mcp(tx_id) +
                  "\"}";
              const std::string evidence_json =
                  "{\"after_sha3_512\":\"" + after_sha + "\",\"before_sha3_512\":\"" + before_sha +
                  "\",\"commit_receipt\":\"" + commit_receipt + "\",\"parent_receipt_ref\":\"" +
                  json_escape_mcp(parent_receipt_ref) + "\",\"reproducibility_class\":\"" +
                  json_escape_mcp(repro_class) + "\",\"state_a_ref\":\"" + before_sha +
                  "\",\"state_c_ref\":\"" + after_sha + "\",\"transition_verdict_trit\":1}";
              const std::string authority_json =
                  "{\"policy_sha3_512\":\"" + policy_sha + "\",\"verdict\":\"Allow\"}";

              std::string evidence_ref_hex;
              std::string sig_b64;
              std::string persist_code;
              std::string persist_err;
              const bool sealed_ok =
                  persist_and_sign_receipt(fs::path{}, meaning_json, evidence_json, authority_json,
                                           evidence_ref_hex, sig_b64, persist_code, persist_err);
              if (!sealed_ok) {
                const bool cleaned = cleanup_tx_files(tx);
                if (cleaned) {
                  active_txs.erase(it);
                }
                structured = "{\"ok\":false,\"trit\":-1,\"committed\":false,\"auto_aborted\":" +
                             std::string(cleaned ? "true" : "false") + ",\"tx_id\":\"" + tx_id +
                             "\",\"code\":\"" + persist_code + "\",\"error\":\"" +
                             json_escape_mcp(persist_err) + "\"}";
              } else {
                bool publish_ok = true;
                size_t published_count = 0;
                if (tx.isolated) {
                  for (size_t idx = 0; idx < tx.entries.size(); ++idx) {
                    if (!write_file_bytes_atomic(jail, tx.entries[idx].target_path,
                                                 after_bytes_list[idx])) {
                      publish_ok = false;
                      break;
                    }
                    ++published_count;
                  }
                  if (!publish_ok) {
                    // All-or-nothing rollback of any entries already published before the failure.
                    for (size_t rb = 0; rb < published_count; ++rb) {
                      std::vector<uint8_t> bbytes;
                      if (read_file_bytes(jail, tx.entries[rb].backup_path, bbytes) &&
                          sha3_512_hex(bbytes) == tx.entries[rb].before_sha3_512) {
                        (void)write_file_bytes_atomic(jail, tx.entries[rb].target_path, bbytes);
                      }
                    }
                  }
                }
                if (!publish_ok) {
                  structured =
                      "{\"ok\":false,\"trit\":-1,\"committed\":false,\"error\":\"failed publishing "
                      "staged artifact to target_path\"}";
                } else {
                  std::error_code ec;
                  for (const auto& entry : tx.entries) {
                    fs::remove(entry.backup_path, ec);
                    if (tx.isolated && !entry.staging_path.empty()) {
                      fs::remove(entry.staging_path, ec);
                    }
                    last_commit_receipts[entry.target_path.string()] = commit_receipt;
                  }
                  active_txs.erase(it);
                  structured = "{\"ok\":true,\"trit\":1,\"transition_verdict_trit\":1,"
                               "\"verdict\":\"Allow\",\"committed\":true,\"tx_id\":\"" +
                               tx_id + "\",\"agent_id\":\"" + json_escape_mcp(tx.agent_id) +
                               "\",\"source_plane\":\"" + json_escape_mcp(source_plane) +
                               "\",\"target_plane\":\"" + json_escape_mcp(target_plane) +
                               "\",\"transition_kind\":\"" + json_escape_mcp(transition_kind) +
                               "\",\"state_a_ref\":\"" + before_sha + "\",\"state_c_ref\":\"" +
                               after_sha + "\",\"before_sha3_512\":\"" + before_sha +
                               "\",\"after_sha3_512\":\"" + after_sha + "\",\"commit_receipt\":\"" +
                               commit_receipt + "\",\"parent_receipt_ref\":\"" +
                               json_escape_mcp(parent_receipt_ref) + "\",\"policy_sha3_512\":\"" +
                               policy_sha + "\",\"reproducibility_class\":\"" +
                               json_escape_mcp(repro_class) + "\",\"evidence_canonfs_ref\":\"" +
                               evidence_ref_hex + "\",\"receipt_canonfs_ref\":\"" +
                               evidence_ref_hex + "\",\"ed25519_signature_b64\":\"" + sig_b64 +
                               "\",\"dualrail_sparse128_blocks_skipped\":" +
                               std::to_string(vm_skipped_blocks) +
                               ",\"dualrail_fallback_count\":0,\"repeat_sha3_identical\":" +
                               (vm_repeat_verified ? "true" : "null") +
                               ",\"changed\":" + (changed ? "true" : "false");
                  if (!matched_path_rule.empty()) {
                    structured += ",\"matched_path_rule\":\"" + json_escape_mcp(matched_path_rule) +
                                  "\",\"relative_path\":\"" + json_escape_mcp(matched_rel_path) +
                                  "\"";
                  }
                  if (!vm_exec_receipt.empty()) {
                    structured += ",\"vm_execution_receipt\":\"" + vm_exec_receipt + "\"";
                  }
                  if (!vm_program_sha.empty()) {
                    structured += ",\"program_sha3_512\":\"" + vm_program_sha + "\"";
                  }
                  if (tx.is_group) {
                    structured +=
                        ",\"group\":true,\"file_count\":" + std::to_string(tx.entries.size()) +
                        ",\"committed_paths\":[";
                    for (size_t idx = 0; idx < tx.entries.size(); ++idx) {
                      if (idx > 0) structured += ",";
                      structured +=
                          "\"" + json_escape_mcp(jail.relative_posix(tx.entries[idx].target_path)) +
                          "\"";
                    }
                    structured += "]";
                  }
                  structured += "}";
                }
              }
            }
          }
        }
      } else if (name == "t81.verify_subgraph") {
        const std::string bc_path = arg_str(args, "bytecode_path");
        const std::string bc_hex = arg_str(args, "bytecode_hex");
        std::vector<uint8_t> raw;
        bool loaded_ok = false;
        if (!bc_hex.empty()) {
          loaded_ok = decode_hex_bytes(bc_hex, raw);
        } else if (!bc_path.empty()) {
          loaded_ok = read_file_bytes(jail, bc_path, raw);
        }
        if (!loaded_ok || raw.empty()) {
          structured = "{\"ok\":false,\"verdict\":\"REJECT_INVALID_INPUT\","
                       "\"hint\":\"provide valid bytecode_hex or readable bytecode_path\"}";
        } else {
          t81::tisc::Program dec_prog;
          std::string err_code;
          if (!decode_tisc_program_payload(jail, raw, dec_prog, err_code)) {
            structured = "{\"ok\":false,\"verdict\":\"" + err_code + "\"}";
          } else {
            const auto vr = verify_tisc_subgraph(dec_prog);
            const std::string prog_sha = sha3_512_hex(raw);
            const std::string rec_backend =
                vr.matmul_count >= 4 ? "gpu_dualrail_fused" : "cpu_dualrail_neon";
            structured =
                "{\"ok\":" + std::string(vr.ok ? "true" : "false") + ",\"verdict\":\"" +
                vr.verdict + "\",\"instruction_count\":" + std::to_string(dec_prog.insns.size()) +
                ",\"matmul_count\":" + std::to_string(vr.matmul_count) +
                ",\"bytecode_bytes\":" + std::to_string(raw.size()) + ",\"program_sha3_512\":\"" +
                prog_sha + "\",\"recommended_backend\":\"" + rec_backend + "\"}";
          }
        }
      } else if (name == "t81.run_subgraph") {
        const std::string bc_path = arg_str(args, "bytecode_path");
        const std::string bc_hex = arg_str(args, "bytecode_hex");
        const std::string ppath = arg_str(args, "policy_path");
        const std::string croot_arg = arg_str(args, "canonfs_root");
        std::vector<uint8_t> raw;
        bool loaded_ok = false;
        if (!bc_hex.empty()) {
          loaded_ok = decode_hex_bytes(bc_hex, raw);
        } else if (!bc_path.empty()) {
          loaded_ok = read_file_bytes(jail, bc_path, raw);
        }
        if (!loaded_ok || raw.empty()) {
          structured = "{\"ok\":false,\"verdict\":\"REJECT_INVALID_INPUT\","
                       "\"hint\":\"provide valid bytecode_hex or readable bytecode_path\"}";
        } else {
          t81::tisc::Program dec_prog;
          std::string err_code;
          if (!decode_tisc_program_payload(jail, raw, dec_prog, err_code)) {
            structured = "{\"ok\":false,\"verdict\":\"" + err_code + "\"}";
          } else {
            const auto vr = verify_tisc_subgraph(dec_prog);
            const std::string prog_sha = sha3_512_hex(raw);
            if (!vr.ok) {
              structured = "{\"ok\":false,\"verdict\":\"" + vr.verdict +
                           "\",\"executed\":false,\"program_sha3_512\":\"" + prog_sha + "\"}";
            } else if (ppath.empty()) {
              structured = "{\"ok\":false,\"verdict\":\"REJECT_MISSING_POLICY\","
                           "\"executed\":false,\"program_sha3_512\":\"" +
                           prog_sha + "\"}";
            } else {
              t81::axion::Policy pol;
              bool pol_ok = true;
              {
                std::vector<uint8_t> pbytes;
                if (!read_file_bytes(jail, ppath, pbytes)) {
                  pol_ok = false;
                } else {
                  auto parsed = t81::axion::parse_policy(std::string(pbytes.begin(), pbytes.end()));
                  if (!parsed.has_value()) {
                    pol_ok = false;
                  } else {
                    pol = std::move(parsed.value());
                  }
                }
              }
              std::optional<fs::path> resolved_croot;
              std::string croot_reject_verdict = "REJECT_INVALID_POLICY";
              if (pol_ok && !croot_arg.empty()) {
                fs::path cr;
                if (!jail.resolve(croot_arg, cr)) {
                  pol_ok = false;
                  croot_reject_verdict = "REJECT_CANONFS_OUTSIDE_ROOT";
                } else {
                  std::ostringstream cap;
                  std::streambuf* old_buf = std::cout.rdbuf(cap.rdbuf());
                  const int rc = run_canonfs_fsck_json(cr.string());
                  std::cout.rdbuf(old_buf);
                  if (rc != 0) {
                    pol_ok = false;
                    croot_reject_verdict = "REJECT_CANONFS_FSCK_FAILED";
                  } else {
                    resolved_croot = cr;
                  }
                }
              } else if (pol_ok && program_uses_canonfs_opcodes(dec_prog)) {
                std::error_code ec;
                if (const char* env_c = std::getenv("T81_CANONFS_ROOT");
                    env_c != nullptr && *env_c != '\0') {
                  fs::path cr;
                  if (!jail.resolve(std::string(env_c), cr)) {
                    pol_ok = false;
                    croot_reject_verdict = "REJECT_CANONFS_OUTSIDE_ROOT";
                  } else {
                    std::ostringstream cap;
                    std::streambuf* old_buf = std::cout.rdbuf(cap.rdbuf());
                    const int rc = run_canonfs_fsck_json(cr.string());
                    std::cout.rdbuf(old_buf);
                    if (rc != 0) {
                      pol_ok = false;
                      croot_reject_verdict = "REJECT_CANONFS_FSCK_FAILED";
                    } else {
                      resolved_croot = cr;
                    }
                  }
                } else if (!jail.roots.empty()) {
                  const fs::path def_croot = jail.roots.front() / ".t81_canonfs";
                  const fs::file_status st = fs::symlink_status(def_croot, ec);
                  const bool not_found = (st.type() == fs::file_type::not_found) ||
                                         (ec == std::errc::no_such_file_or_directory);
                  if (!not_found) {
                    fs::path cr;
                    if (ec || fs::is_symlink(st) || !fs::is_directory(st) ||
                        !jail.resolve(def_croot, cr)) {
                      pol_ok = false;
                      croot_reject_verdict = "REJECT_CANONFS_OUTSIDE_ROOT";
                    } else {
                      std::ostringstream cap;
                      std::streambuf* old_buf = std::cout.rdbuf(cap.rdbuf());
                      const int rc = run_canonfs_fsck_json(cr.string());
                      std::cout.rdbuf(old_buf);
                      if (rc != 0) {
                        pol_ok = false;
                        croot_reject_verdict = "REJECT_CANONFS_FSCK_FAILED";
                      } else {
                        resolved_croot = cr;
                      }
                    }
                  }
                }
              }
              if (!pol_ok) {
                structured = "{\"ok\":false,\"verdict\":\"" + croot_reject_verdict +
                             "\",\"executed\":false,\"program_sha3_512\":\"" + prog_sha + "\"}";
              } else {
                t81::vm::internal::reset_dualrail_telemetry();
                auto vm = t81::vm::make_interpreter_vm(std::make_unique<t81::axion::AIHookEngine>(
                    std::make_unique<t81::axion::PolicyEngine>(pol)));
                if (resolved_croot.has_value()) {
                  vm->set_canonfs_root(*resolved_croot);
                }
                vm->load_program(dec_prog);
                const auto run_res = vm->run_to_halt();
                const auto dr_tel = t81::vm::internal::dualrail_telemetry();
                const bool halted = run_res.has_value();
                const int trap_code = halted ? 0 : static_cast<int>(run_res.error());
                const std::string trap_name = halted ? "" : trap_name_str(run_res.error());
                const uint64_t fault_pc =
                    vm->state().contexts.empty() ? 0ULL : vm->state().contexts[0].pc;
                const int64_t reg2_val =
                    vm->state().contexts.empty() ? 0LL : vm->state().contexts[0].registers[2];
                const auto& printed_vec = vm->state().printed_output;
                std::string printed_json = "[";
                for (size_t pi = 0; pi < printed_vec.size(); ++pi) {
                  if (pi > 0) printed_json += ",";
                  printed_json += "\"" + json_escape_mcp(printed_vec[pi]) + "\"";
                }
                printed_json += "]";
                const size_t ax_events = vm->state().axion_log.size();
                const std::string last_ax_reason =
                    ax_events == 0 ? "" : vm->state().axion_log.back().verdict.reason;
                const std::string rec_in =
                    prog_sha + "|" + (halted ? "HALT" : "TRAP") + "|" + std::to_string(trap_code) +
                    "|" + std::to_string(ax_events) + "|" + std::to_string(dr_tel.fastpath_hits) +
                    "|" + std::to_string(dr_tel.fallback_count);
                const std::vector<uint8_t> rec_bytes(rec_in.begin(), rec_in.end());
                const std::string exec_rec = sha3_512_hex(rec_bytes);
                const std::string policy_sha =
                    t81::provider::ProviderGovernor::compute_policy_sha3_512(pol);
                std::string evidence_ref_hex;
                std::string sig_b64;
                std::string persist_code;
                std::string persist_err;
                const std::string meaning_json =
                    "{\"action_type\":\"mcp.run_subgraph\",\"program_sha3_512\":\"" + prog_sha +
                    "\"}";
                const std::string evidence_json = "{\"execution_receipt\":\"" + exec_rec +
                                                  "\",\"halted\":" + (halted ? "true" : "false") +
                                                  ",\"reproducibility_class\":\"deterministic\"}";
                const std::string authority_json = "{\"policy_sha3_512\":\"" + policy_sha +
                                                   "\",\"verdict\":\"" +
                                                   (halted ? "Allow" : "Deny") + "\"}";
                const bool sealed_ok = persist_and_sign_receipt(
                    fs::path{}, meaning_json, evidence_json, authority_json, evidence_ref_hex,
                    sig_b64, persist_code, persist_err);
                if (!sealed_ok) {
                  structured = "{\"ok\":false,\"verdict\":\"" + persist_code +
                               "\",\"executed\":false,\"error\":\"" + json_escape_mcp(persist_err) +
                               "\"}";
                } else {
                  structured =
                      std::string("{\"ok\":") + (halted ? "true" : "false") + ",\"verdict\":\"" +
                      (halted ? "VERIFIED_AND_EXECUTED" : "VM_TRAP") +
                      "\",\"executed\":true,\"halted\":" + (halted ? "true" : "false") +
                      ",\"trap_code\":" + std::to_string(trap_code) + ",\"trap_name\":\"" +
                      trap_name + "\",\"fault_pc\":" + std::to_string(fault_pc) +
                      ",\"register_2\":" + std::to_string(reg2_val) +
                      ",\"printed_output\":" + printed_json + ",\"last_axion_reason\":\"" +
                      json_escape_mcp(last_ax_reason) +
                      "\",\"dualrail_fastpath_hits\":" + std::to_string(dr_tel.fastpath_hits) +
                      ",\"dualrail_dense_hits\":" + std::to_string(dr_tel.dense_hits) +
                      ",\"dualrail_sparse128_hits\":" + std::to_string(dr_tel.sparse128_hits) +
                      ",\"dualrail_sparse128_blocks_skipped\":" +
                      std::to_string(dr_tel.sparse128_blocks_skipped) +
                      ",\"dualrail_fallback_count\":" + std::to_string(dr_tel.fallback_count) +
                      ",\"instruction_count\":" + std::to_string(dec_prog.insns.size()) +
                      ",\"matmul_count\":" + std::to_string(vr.matmul_count) +
                      ",\"axion_events\":" + std::to_string(ax_events) +
                      ",\"program_sha3_512\":\"" + prog_sha + "\",\"policy_sha3_512\":\"" +
                      policy_sha +
                      "\",\"reproducibility_class\":\"deterministic\",\"evidence_canonfs_ref\":\"" +
                      evidence_ref_hex + "\",\"receipt_canonfs_ref\":\"" + evidence_ref_hex +
                      "\",\"ed25519_signature_b64\":\"" + sig_b64 + "\",\"execution_receipt\":\"" +
                      exec_rec + "\"}";
                }
              }
            }
          }
        }
      } else if (name == "t81.diff_check") {
        const std::string bp_path = arg_str(args, "base_pos_path");
        const std::string bn_path = arg_str(args, "base_neg_path");
        const std::string cp_path = arg_str(args, "candidate_pos_path");
        const std::string cn_path = arg_str(args, "candidate_neg_path");
        double max_flip_pct = 1.0;
        const bool max_ok = arg_double(args, "max_flip_pct", 1.0, max_flip_pct) &&
                            max_flip_pct >= 0.0 && max_flip_pct <= 100.0;
        std::vector<uint8_t> bp, bn, cp, cn;
        if (!max_ok) {
          structured = "{\"ok\":false,\"allowed\":false,\"verdict\":\"REJECT_INVALID_ARGUMENT\"}";
        } else if (bp_path.empty() || bn_path.empty() || cp_path.empty() || cn_path.empty()) {
          structured = "{\"ok\":false,\"allowed\":false,\"verdict\":\"REJECT_INVALID_INPUT\","
                       "\"error\":\"missing required path arguments\","
                       "\"expected\":[\"base_pos_path\",\"base_neg_path\",\"candidate_pos_path\","
                       "\"candidate_neg_path\"]}";
        } else if (!read_file_bytes(jail, bp_path, bp) || !read_file_bytes(jail, bn_path, bn) ||
                   !read_file_bytes(jail, cp_path, cp) || !read_file_bytes(jail, cn_path, cn)) {
          structured = "{\"ok\":false,\"allowed\":false,\"verdict\":\"REJECT_IO_ERROR\"}";
        } else if (bp.empty() || bp.size() != bn.size() || bp.size() != cp.size() ||
                   bp.size() != cn.size() || (bp.size() % 8 != 0)) {
          structured = "{\"ok\":false,\"allowed\":false,\"verdict\":\"REJECT_SIZE_MISMATCH\"}";
        } else {
          const size_t words = bp.size() / 8;
          const uint64_t total_weights = static_cast<uint64_t>(words) * 64ULL;
          uint64_t flips = 0;
          bool disjoint_ok = true;
          for (size_t w = 0; w < words; ++w) {
            uint64_t p0 = 0, n0 = 0, p1 = 0, n1 = 0;
            std::memcpy(&p0, bp.data() + w * 8, 8);
            std::memcpy(&n0, bn.data() + w * 8, 8);
            std::memcpy(&p1, cp.data() + w * 8, 8);
            std::memcpy(&n1, cn.data() + w * 8, 8);
            if (((p0 & n0) | (p1 & n1)) != 0ULL) {
              disjoint_ok = false;
              break;
            }
            flips += static_cast<uint64_t>(std::popcount((p0 ^ p1) | (n0 ^ n1)));
          }
          if (!disjoint_ok) {
            structured =
                "{\"ok\":false,\"allowed\":false,\"verdict\":\"REJECT_NON_DISJOINT_PLANES\"}";
          } else {
            const double flip_pct =
                100.0 * static_cast<double>(flips) / static_cast<double>(total_weights);
            const bool allowed = (flip_pct <= max_flip_pct);
            std::vector<uint8_t> b_cat = bp;
            b_cat.insert(b_cat.end(), bn.begin(), bn.end());
            std::vector<uint8_t> c_cat = cp;
            c_cat.insert(c_cat.end(), cn.begin(), cn.end());
            std::ostringstream oss;
            oss << std::fixed << std::setprecision(4) << "{\"ok\":" << (allowed ? "true" : "false")
                << ",\"allowed\":" << (allowed ? "true" : "false") << ",\"verdict\":\""
                << (allowed ? "ADMIT_WITHIN_FLIP_BUDGET" : "DENY_EXCEEDS_FLIP_BUDGET")
                << "\",\"total_weights\":" << total_weights << ",\"flipped_weights\":" << flips
                << ",\"flip_pct\":" << flip_pct << ",\"max_flip_pct\":" << max_flip_pct
                << ",\"base_sha3_512\":\"" << sha3_512_hex(b_cat) << "\",\"candidate_sha3_512\":\""
                << sha3_512_hex(c_cat) << "\"}";
            structured = oss.str();
          }
        }
      } else if (name == "t81.memory_search") {
        const std::string ip_path = arg_str(args, "index_pos_path");
        const std::string in_path = arg_str(args, "index_neg_path");
        const std::string qp_path = arg_str(args, "query_pos_path");
        const std::string qn_path = arg_str(args, "query_neg_path");
        uint64_t dim_u64 = 0;
        uint64_t top_k_u64 = 5;
        const bool dims_ok =
            arg_u64(args, "dim", 0, dim_u64) && arg_u64(args, "top_k", 5, top_k_u64);
        const size_t dim = static_cast<size_t>(dim_u64);
        const size_t top_k_req = static_cast<size_t>(top_k_u64);
        std::vector<uint8_t> ip, in, qp, qn;
        if (!dims_ok || dim == 0 || (dim % 64 != 0) || !read_file_bytes(jail, ip_path, ip) ||
            !read_file_bytes(jail, in_path, in) || !read_file_bytes(jail, qp_path, qp) ||
            !read_file_bytes(jail, qn_path, qn)) {
          structured = "{\"ok\":false,\"error\":\"invalid dim or unreadable index/query files\"}";
        } else {
          const size_t row_bytes = (dim / 64) * 8;
          if (ip.empty() || ip.size() != in.size() || (ip.size() % row_bytes != 0) ||
              qp.size() != row_bytes || qn.size() != row_bytes) {
            structured = "{\"ok\":false,\"error\":\"index/query byte size mismatch\"}";
          } else {
            const size_t W64 = dim / 64;
            const size_t docs = ip.size() / row_bytes;
            const size_t top_k = std::min(std::max<size_t>(top_k_req, 1), docs);
            std::vector<uint64_t> qpw(W64), qnw(W64);
            std::memcpy(qpw.data(), qp.data(), row_bytes);
            std::memcpy(qnw.data(), qn.data(), row_bytes);

            std::vector<int32_t> scores(docs, 0);
            for (size_t d = 0; d < docs; ++d) {
              int32_t acc = 0;
              const uint8_t* dp = ip.data() + d * row_bytes;
              const uint8_t* dn = in.data() + d * row_bytes;
              for (size_t w = 0; w < W64; ++w) {
                uint64_t bp = 0, bn = 0;
                std::memcpy(&bp, dp + w * 8, 8);
                std::memcpy(&bn, dn + w * 8, 8);
                acc += std::popcount((qpw[w] & bp) | (qnw[w] & bn)) -
                       std::popcount((qpw[w] & bn) | (qnw[w] & bp));
              }
              scores[d] = acc;
            }

            std::vector<size_t> idx(docs);
            std::iota(idx.begin(), idx.end(), 0);
            std::partial_sort(idx.begin(), idx.begin() + static_cast<std::ptrdiff_t>(top_k),
                              idx.end(), [&](size_t a, size_t b) {
                                if (scores[a] != scores[b]) return scores[a] > scores[b];
                                return a < b;
                              });

            std::vector<uint8_t> idx_cat = ip;
            idx_cat.insert(idx_cat.end(), in.begin(), in.end());
            const std::string idx_sha = sha3_512_hex(idx_cat);

            std::ostringstream res_arr;
            std::string rec_canon = idx_sha + "|";
            res_arr << "[";
            for (size_t i = 0; i < top_k; ++i) {
              if (i > 0) res_arr << ",";
              res_arr << "{\"doc_id\":" << idx[i] << ",\"score\":" << scores[idx[i]] << "}";
              rec_canon += std::to_string(idx[i]) + ":" + std::to_string(scores[idx[i]]) + ",";
            }
            res_arr << "]";
            const std::vector<uint8_t> rec_bytes(rec_canon.begin(), rec_canon.end());
            structured = "{\"ok\":true,\"docs_searched\":" + std::to_string(docs) +
                         ",\"dim\":" + std::to_string(dim) + ",\"top_k\":" + std::to_string(top_k) +
                         ",\"results\":" + res_arr.str() + ",\"index_sha3_512\":\"" + idx_sha +
                         "\",\"retrieval_receipt\":\"" + sha3_512_hex(rec_bytes) + "\"}";
          }
        }
      } else if (name == "t81.adapter_apply") {
        const std::string bp_path = arg_str(args, "base_pos_path");
        const std::string bn_path = arg_str(args, "base_neg_path");
        const std::string dp_path = arg_str(args, "delta_pos_path");
        const std::string dn_path = arg_str(args, "delta_neg_path");
        const std::string sbdr_path = arg_str(args, "delta_sbdr_path");
        const std::string op_path = arg_str(args, "out_pos_path");
        const std::string on_path = arg_str(args, "out_neg_path");
        double max_flip_pct = 100.0;
        const bool max_ok = arg_double(args, "max_flip_pct", 100.0, max_flip_pct) &&
                            max_flip_pct >= 0.0 && max_flip_pct <= 100.0;
        const bool use_sbdr = !sbdr_path.empty();
        std::vector<uint8_t> bp, bn, dp, dn, sbdr;
        bool io_ok = max_ok && !bp_path.empty() && !bn_path.empty() && !op_path.empty() &&
                     !on_path.empty() && read_file_bytes(jail, bp_path, bp) &&
                     read_file_bytes(jail, bn_path, bn);
        if (io_ok) {
          if (use_sbdr) {
            io_ok = read_file_bytes(jail, sbdr_path, sbdr);
          } else {
            io_ok = !dp_path.empty() && !dn_path.empty() && read_file_bytes(jail, dp_path, dp) &&
                    read_file_bytes(jail, dn_path, dn);
          }
        }
        if (!io_ok) {
          structured = "{\"ok\":false,\"applied\":false,\"verdict\":\"REJECT_IO_ERROR\"}";
        } else if (bp.empty() || bp.size() != bn.size() || (bp.size() % 8 != 0) ||
                   (!use_sbdr && (bp.size() != dp.size() || bp.size() != dn.size()))) {
          structured = "{\"ok\":false,\"applied\":false,\"verdict\":\"REJECT_SIZE_MISMATCH\"}";
        } else {
          const size_t words = bp.size() / 8;
          const uint64_t total_weights = static_cast<uint64_t>(words) * 64ULL;
          std::vector<uint8_t> op = bp;
          std::vector<uint8_t> on = bn;
          uint64_t flips = 0;
          uint64_t active_blocks = 0;
          std::string reject_verdict;

          // Validate base planes are disjoint
          for (size_t w = 0; w < words; ++w) {
            uint64_t wp = 0, wn = 0;
            std::memcpy(&wp, bp.data() + w * 8, 8);
            std::memcpy(&wn, bn.data() + w * 8, 8);
            if ((wp & wn) != 0ULL) {
              reject_verdict = "REJECT_NON_DISJOINT_PLANES";
              break;
            }
          }

          if (reject_verdict.empty() && use_sbdr) {
            // Canonical SBDR1 format: "SBDR1\0\0\0" (8B) | total_words (u64) |
            // mask[(W+63)/64] (u64[]) | active_blocks * (pos u64, neg u64)
            static constexpr uint8_t kMagic[8] = {'S', 'B', 'D', 'R', '1', 0, 0, 0};
            const size_t mask_words = (words + 63) / 64;
            const size_t header_bytes = 16 + mask_words * 8;
            if (sbdr.size() < header_bytes || std::memcmp(sbdr.data(), kMagic, 8) != 0) {
              reject_verdict = "REJECT_INVALID_SBDR1_HEADER";
            } else {
              uint64_t file_words = 0;
              std::memcpy(&file_words, sbdr.data() + 8, 8);
              if (file_words != static_cast<uint64_t>(words)) {
                reject_verdict = "REJECT_SIZE_MISMATCH";
              } else {
                for (size_t m = 0; m < mask_words; ++m) {
                  uint64_t mw = 0;
                  std::memcpy(&mw, sbdr.data() + 16 + m * 8, 8);
                  if (m + 1 == mask_words && (words % 64) != 0) {
                    const uint64_t valid_mask = (1ULL << (words % 64)) - 1ULL;
                    if ((mw & ~valid_mask) != 0ULL) {
                      reject_verdict = "REJECT_NON_CANONICAL_SBDR1_MASK";
                      break;
                    }
                  }
                  active_blocks += static_cast<uint64_t>(std::popcount(mw));
                }
                if (reject_verdict.empty() &&
                    sbdr.size() != header_bytes + static_cast<size_t>(active_blocks) * 16) {
                  reject_verdict = "REJECT_INVALID_SBDR1_LENGTH";
                }
              }
            }
            if (reject_verdict.empty()) {
              size_t payload_off = header_bytes;
              for (size_t m = 0; m < mask_words && reject_verdict.empty(); ++m) {
                uint64_t bits = 0;
                std::memcpy(&bits, sbdr.data() + 16 + m * 8, 8);
                while (bits != 0ULL) {
                  const unsigned tz = static_cast<unsigned>(std::countr_zero(bits));
                  const size_t w = (m << 6) + tz;
                  uint64_t wp = 0, wn = 0, ap = 0, an = 0;
                  std::memcpy(&wp, op.data() + w * 8, 8);
                  std::memcpy(&wn, on.data() + w * 8, 8);
                  std::memcpy(&ap, sbdr.data() + payload_off, 8);
                  std::memcpy(&an, sbdr.data() + payload_off + 8, 8);
                  payload_off += 16;
                  if ((ap & an) != 0ULL) {
                    reject_verdict = "REJECT_NON_DISJOINT_PLANES";
                    break;
                  }
                  if ((ap | an) == 0ULL) {
                    reject_verdict = "REJECT_NON_CANONICAL_SBDR1_ZERO_BLOCK";
                    break;
                  }
                  const uint64_t rp = (wp & ~an) | (ap & ~wn);
                  const uint64_t rn = (wn & ~ap) | (an & ~wp);
                  std::memcpy(op.data() + w * 8, &rp, 8);
                  std::memcpy(on.data() + w * 8, &rn, 8);
                  flips += static_cast<uint64_t>(std::popcount((wp ^ rp) | (wn ^ rn)));
                  bits &= (bits - 1ULL);
                }
              }
            }
          } else if (reject_verdict.empty()) {
            for (size_t w = 0; w < words; ++w) {
              uint64_t wp = 0, wn = 0, ap = 0, an = 0;
              std::memcpy(&wp, bp.data() + w * 8, 8);
              std::memcpy(&wn, bn.data() + w * 8, 8);
              std::memcpy(&ap, dp.data() + w * 8, 8);
              std::memcpy(&an, dn.data() + w * 8, 8);
              if ((ap & an) != 0ULL) {
                reject_verdict = "REJECT_NON_DISJOINT_PLANES";
                break;
              }
              if ((ap | an) != 0ULL) ++active_blocks;
              const uint64_t rp = (wp & ~an) | (ap & ~wn);
              const uint64_t rn = (wn & ~ap) | (an & ~wp);
              std::memcpy(op.data() + w * 8, &rp, 8);
              std::memcpy(on.data() + w * 8, &rn, 8);
              flips += static_cast<uint64_t>(std::popcount((wp ^ rp) | (wn ^ rn)));
            }
          }

          if (!reject_verdict.empty()) {
            structured = "{\"ok\":false,\"applied\":false,\"verdict\":\"" + reject_verdict + "\"}";
          } else {
            const double flip_pct =
                100.0 * static_cast<double>(flips) / static_cast<double>(total_weights);
            const bool within_budget = (flip_pct <= max_flip_pct);
            std::vector<uint8_t> b_cat = bp;
            b_cat.insert(b_cat.end(), bn.begin(), bn.end());
            std::vector<uint8_t> m_cat = op;
            m_cat.insert(m_cat.end(), on.begin(), on.end());
            const std::string b_sha = sha3_512_hex(b_cat);
            std::string d_sha;
            if (use_sbdr) {
              d_sha = sha3_512_hex(sbdr);
            } else {
              std::vector<uint8_t> d_cat = dp;
              d_cat.insert(d_cat.end(), dn.begin(), dn.end());
              d_sha = sha3_512_hex(d_cat);
            }
            const std::string m_sha = sha3_512_hex(m_cat);
            const std::string rec_in =
                b_sha + "|" + d_sha + "|" + m_sha + "|" + std::to_string(flips);
            const std::vector<uint8_t> rec_bytes(rec_in.begin(), rec_in.end());
            const std::string adapter_rec = sha3_512_hex(rec_bytes);

            bool wrote_ok = false;
            if (within_budget) {
              wrote_ok = write_file_bytes_atomic(jail, op_path, op) &&
                         write_file_bytes_atomic(jail, on_path, on);
            }
            const bool ok = within_budget && wrote_ok;
            const std::string verdict =
                !within_budget ? "DENY_EXCEEDS_FLIP_BUDGET"
                               : (wrote_ok ? "APPLIED_WITHIN_BUDGET" : "REJECT_WRITE_ERROR");
            const double dense_bytes = static_cast<double>(bp.size() + bn.size());
            const double delta_bytes = use_sbdr ? static_cast<double>(sbdr.size()) : dense_bytes;
            std::ostringstream oss;
            oss << std::fixed << std::setprecision(4) << "{\"ok\":" << (ok ? "true" : "false")
                << ",\"applied\":" << (ok ? "true" : "false") << ",\"verdict\":\"" << verdict
                << "\",\"delta_format\":\"" << (use_sbdr ? "sbdr1" : "dense")
                << "\",\"total_weights\":" << total_weights
                << ",\"active_blocks\":" << active_blocks
                << ",\"compression_ratio\":" << (dense_bytes / std::max(1.0, delta_bytes))
                << ",\"effective_flips\":" << flips << ",\"flip_pct\":" << flip_pct
                << ",\"max_flip_pct\":" << max_flip_pct << ",\"base_sha3_512\":\"" << b_sha
                << "\",\"delta_sha3_512\":\"" << d_sha << "\",\"merged_sha3_512\":\"" << m_sha
                << "\",\"adapter_receipt\":\"" << adapter_rec << "\"}";
            structured = oss.str();
          }
        }
      } else if (name == "t81.receipt_inspect") {
        const std::string ledger_arg = arg_str(args, "ledger_dir");
        ReceiptLedgerFilter filter;
        filter.receipt_ref = arg_str(args, "receipt_ref");
        filter.quarantine_ref = arg_str(args, "quarantine_ref");
        filter.agent_id = arg_str(args, "agent_id");
        filter.verdict = arg_str(args, "verdict");
        filter.status = arg_str(args, "status");
        const auto trit_it = args.obj.find("trit");
        if (trit_it != args.obj.end() && trit_it->second.kind == JsonNode::Kind::Number) {
          int64_t parsed_trit = 2;
          if (arg_int64_strict(args, "trit", parsed_trit, 2) && parsed_trit >= -1 &&
              parsed_trit <= 1) {
            filter.trit = static_cast<int>(parsed_trit);
          }
        }
        int64_t parsed_limit = 0;
        if (arg_int64_strict(args, "limit", parsed_limit, 0) && parsed_limit > 0) {
          filter.limit = static_cast<int>(parsed_limit);
        }
        const fs::path requested = ledger_arg.empty() ? (jail.roots.front() / ".t81_receipt_ledger")
                                                      : fs::path(ledger_arg);
        fs::path canon_ledger;
        if (!jail.resolve(requested, canon_ledger)) {
          structured = io_failure_json(jail, "path is outside the MCP filesystem root");
        } else {
          const auto inspect_res = inspect_receipt_ledger_readonly(canon_ledger, filter);
          structured = inspect_res.json;
        }
      } else if (name == "t81.policy_preflight") {
        const std::string ppath = arg_str(args, "policy_path");
        const auto paths_it = args.obj.find("paths");
        const auto cmds_it = args.obj.find("commands");
        const bool has_paths =
            (paths_it != args.obj.end() && paths_it->second.kind == JsonNode::Kind::Array);
        const bool has_cmds =
            (cmds_it != args.obj.end() && cmds_it->second.kind == JsonNode::Kind::Array);
        if (ppath.empty() || (!has_paths && !has_cmds)) {
          structured =
              "{\"ok\":false,\"code\":\"ERR_MISSING_ARG\",\"error\":\"missing required arguments: "
              "policy_path and paths or commands array\",\"expected\":[\"policy_path\",\"paths\"]}";
        } else {
          std::vector<uint8_t> pbytes;
          if (!read_file_bytes(jail, ppath, pbytes)) {
            structured = "{\"ok\":false,\"code\":\"POLICY_IO_ERROR\",\"error\":\"could not open "
                         "policy file\"}";
          } else {
            const std::string policy_text(pbytes.begin(), pbytes.end());
            auto parsed_pol = t81::axion::parse_policy(policy_text);
            if (!parsed_pol) {
              structured = "{\"ok\":false,\"code\":\"POLICY_PARSE_ERROR\",\"error\":\"" +
                           json_escape_mcp(parsed_pol.error()) +
                           "\",\"hint\":\"use valid .apl clauses such as (tier 1), "
                           "(require-axion-event (reason \\\"allow-path:src/**\\\"))\"}";
            } else {
              const std::string policy_sha = sha3_512_hex(pbytes);
              int allow_cnt = 0, defer_cnt = 0, deny_cnt = 0;
              std::string results_json = "[";
              bool first = true;
              if (has_paths) {
                for (const auto& item : paths_it->second.arr) {
                  if (item.kind != JsonNode::Kind::String || item.str.empty()) continue;
                  if (!first) results_json += ",";
                  first = false;
                  fs::path canon;
                  int p_trit = -1;
                  std::string p_verdict = "Deny";
                  std::string p_code = "ERR_POLICY_PATH_DENIED";
                  std::string p_rule;
                  std::string p_rel;
                  if (!jail.resolve(item.str, canon)) {
                    p_code = "ERR_PATH_JAIL_VIOLATION";
                    ++deny_cnt;
                  } else {
                    p_rel = jail.relative_posix(canon);
                    if (canon.filename() == "axion_root.apl") {
                      p_code = "ERR_AXION_POLICY_IMMUTABLE";
                      ++deny_cnt;
                    } else {
                      const PathCapResult pcap = evaluate_path_capability(policy_text, jail, canon);
                      p_rule = pcap.matched_rule;
                      if (pcap.verdict == PathCapVerdict::Deny) {
                        p_trit = -1;
                        p_verdict = "Deny";
                        p_code = "ERR_POLICY_PATH_DENIED";
                        ++deny_cnt;
                      } else if (pcap.verdict == PathCapVerdict::Defer) {
                        p_trit = 0;
                        p_verdict = "Defer";
                        p_code = "ERR_POLICY_PATH_DEFERRED";
                        ++defer_cnt;
                      } else if (pcap.verdict == PathCapVerdict::Allow || !pcap.has_allow_rules) {
                        p_trit = 1;
                        p_verdict = "Allow";
                        p_code = "OK";
                        ++allow_cnt;
                      } else {
                        p_trit = -1;
                        p_verdict = "Deny";
                        p_code = "ERR_POLICY_PATH_DENIED";
                        ++deny_cnt;
                      }
                    }
                  }
                  const std::string dr_json =
                      build_decision_reason_json(p_code, p_rule, p_rel, p_trit);
                  results_json += "{\"path\":\"" + json_escape_mcp(item.str) +
                                  "\",\"relative_path\":\"" + json_escape_mcp(p_rel) +
                                  "\",\"trit\":" + std::to_string(p_trit) + ",\"verdict\":\"" +
                                  p_verdict + "\",\"code\":\"" + p_code + "\",\"matched_rule\":\"" +
                                  json_escape_mcp(p_rule) + "\",\"decision_reason\":" + dr_json +
                                  "}";
                }
              }
              results_json += "]";
              std::string cmd_results_json = "[";
              bool cfirst = true;
              if (has_cmds) {
                for (const auto& item : cmds_it->second.arr) {
                  if (item.kind != JsonNode::Kind::String || item.str.empty()) continue;
                  if (!cfirst) cmd_results_json += ",";
                  cfirst = false;
                  const CmdCapResult ccap = evaluate_command_capability(policy_text, item.str);
                  int c_trit = -1;
                  std::string c_verdict = "Deny";
                  std::string c_code = "ERR_POLICY_CMD_DENIED";
                  if (ccap.verdict == PathCapVerdict::Deny) {
                    ++deny_cnt;
                  } else if (ccap.verdict == PathCapVerdict::Defer) {
                    c_trit = 0;
                    c_verdict = "Defer";
                    c_code = "ERR_POLICY_CMD_DEFERRED";
                    ++defer_cnt;
                  } else if (ccap.verdict == PathCapVerdict::Allow || !ccap.has_allow_rules) {
                    c_trit = 1;
                    c_verdict = "Allow";
                    c_code = "OK";
                    ++allow_cnt;
                  } else {
                    ++deny_cnt;
                  }
                  const std::string dr_json =
                      build_decision_reason_json(c_code, ccap.matched_rule, "", c_trit);
                  cmd_results_json += "{\"command\":\"" + json_escape_mcp(item.str) +
                                      "\",\"trit\":" + std::to_string(c_trit) + ",\"verdict\":\"" +
                                      c_verdict + "\",\"code\":\"" + c_code +
                                      "\",\"matched_rule\":\"" +
                                      json_escape_mcp(ccap.matched_rule) +
                                      "\",\"decision_reason\":" + dr_json + "}";
                }
              }
              cmd_results_json += "]";
              structured =
                  "{\"ok\":true,\"dry_run\":true,\"policy_sha3_512\":\"" + policy_sha +
                  "\",\"summary\":{\"total\":" + std::to_string(allow_cnt + defer_cnt + deny_cnt) +
                  ",\"allow_count\":" + std::to_string(allow_cnt) +
                  ",\"defer_count\":" + std::to_string(defer_cnt) +
                  ",\"deny_count\":" + std::to_string(deny_cnt) +
                  ",\"all_allow\":" + (defer_cnt == 0 && deny_cnt == 0 ? "true" : "false") +
                  "},\"results\":" + results_json + ",\"command_results\":" + cmd_results_json +
                  "}";
            }
          }
        }
      }
      bool is_err = true;
      std::string err_tag = "ERR";
      {
        JsonNode parsed_out;
        ScopedJsonParser out_parser(structured);
        if (out_parser.parse(parsed_out) && parsed_out.kind == JsonNode::Kind::Object) {
          const auto ok_it = parsed_out.obj.find("ok");
          if (ok_it != parsed_out.obj.end() && ok_it->second.kind == JsonNode::Kind::Bool) {
            is_err = (ok_it->second.str != "true");
          } else {
            is_err = false;
          }
          const std::string c = arg_str(parsed_out, "code");
          const std::string ec = arg_str(parsed_out, "error_code");
          const std::string v = arg_str(parsed_out, "verdict");
          if (!c.empty())
            err_tag = c;
          else if (!ec.empty())
            err_tag = ec;
          else if (!v.empty())
            err_tag = v;
        }
      }
      const bool compact_mode = arg_bool(args, "compact", env_compact_mode());
      const std::string text_payload =
          compact_mode ? (is_err ? ("err:" + err_tag) : "ok") : structured;
      std::cout << "{\"jsonrpc\":\"2.0\",\"id\":" << id
                << ",\"result\":{\"content\":[{\"type\":\"text\",\"text\":\""
                << json_escape_mcp(text_payload)
                << "\"}],\"isError\":" << (is_err ? "true" : "false")
                << ",\"structured\":" << structured << "}}\n"
                << std::flush;
    } else {
      std::cout << "{\"jsonrpc\":\"2.0\",\"id\":" << id
                << ",\"error\":{\"code\":-32601,\"message\":\"unknown method\"}}\n"
                << std::flush;
    }
  }
  return 0;
}

bool fuzz_mcp_jsonrpc_input(std::string_view raw) {
  JsonNode root;
  ScopedJsonParser parser(raw);
  const bool parsed = parser.parse(root);
  if (parsed && root.kind == JsonNode::Kind::Object) {
    const std::string method = arg_str(root, "method");
    (void)json_escape_mcp(method);
    (void)path_text_has_nul(method);
    (void)arg_bool(root, "compact", false);
    int64_t i64 = 0;
    (void)arg_int64_strict(root, "limit", i64, 0);
    double dval = 0.0;
    (void)arg_double(root, "threshold", 0.0, dval);
    uint64_t u64 = 0;
    (void)arg_u64(root, "max_steps", 0, u64);
    const std::string pat = arg_str(root, "pattern");
    const std::string rel = arg_str(root, "path");
    if (!pat.empty() || !rel.empty()) {
      (void)glob_match_path(pat, rel);
    }
    const std::string policy = arg_str(root, "policy");
    if (!policy.empty()) {
      (void)resolve_floor(policy, method);
      (void)evaluate_advisory_trit(policy, arg_str(root, "advisory"));
    }
  } else {
    // Exercise escaping and glob/policy helpers on raw adversarial bytes too.
    (void)json_escape_mcp(raw);
    const size_t split = raw.find('\n');
    if (split != std::string_view::npos) {
      (void)glob_match_path(raw.substr(0, split), raw.substr(split + 1));
    }
  }
  return parsed;
}

int run_hook_eval_command(const std::vector<std::string>& command_args) {
  if (command_args.empty() || command_args[0] != "eval") {
    std::cerr << "Usage: t81 hook eval --policy <file.apl> [--root <dir>] [--json]\n"
              << "Reads PreToolUse JSON from stdin and returns 0 (Allow) or 2 (Defer/Deny).\n";
    return 1;
  }
  fs::path policy_path = "axion_root.apl";
  fs::path root_dir = fs::current_path();
  bool json_out = true;
  for (size_t i = 1; i < command_args.size(); ++i) {
    const std::string& tok = command_args[i];
    if (tok == "--policy" && i + 1 < command_args.size()) {
      policy_path = command_args[++i];
    } else if (tok == "--root" && i + 1 < command_args.size()) {
      root_dir = command_args[++i];
    } else if (tok == "--json") {
      json_out = true;
    } else if (tok == "--text") {
      json_out = false;
    } else {
      std::cerr << "t81 hook eval: unknown option '" << tok << "'\n";
      return 1;
    }
  }

  auto emit = [&](int trit, const std::string& verdict, const std::string& code,
                  const std::string& rule, const std::string& rel_path,
                  const std::string& err_msg) -> int {
    const char* decision = (trit == 1) ? "allow" : (trit == 0 ? "ask" : "deny");
    const std::string dr_json = build_decision_reason_json(code, rule, rel_path, trit);
    if (json_out) {
      std::cout << "{\"schema\":\"t81.hook-eval.v1\",\"ok\":" << (trit == 1 ? "true" : "false")
                << ",\"trit\":" << trit << ",\"verdict\":\"" << verdict << "\",\"decision\":\""
                << decision << "\",\"code\":\"" << json_escape_mcp(code) << "\",\"matched_rule\":\""
                << json_escape_mcp(rule) << "\",\"decision_reason\":" << dr_json;
      if (!err_msg.empty()) {
        std::cout << ",\"error\":\"" << json_escape_mcp(err_msg) << "\"";
      }
      std::cout << "}\n";
    } else {
      std::cout << "t81 hook eval: " << verdict << " (trit=" << trit << ", decision=" << decision
                << ", code=" << code << ")\n";
    }
    return trit == 1 ? 0 : 2;
  };

  PathJail jail;
  std::error_code ec;
  fs::path abs_root = fs::weakly_canonical(root_dir, ec);
  jail.roots.push_back(ec ? root_dir : abs_root);

  std::ifstream pifs(policy_path, std::ios::binary);
  if (!pifs) {
    return emit(-1, "Deny", "POLICY_IO_ERROR", "", "",
                "could not open policy file: " + policy_path.string());
  }
  const std::string policy_text((std::istreambuf_iterator<char>(pifs)),
                                std::istreambuf_iterator<char>());
  auto parsed_pol = t81::axion::parse_policy(policy_text);
  if (!parsed_pol) {
    return emit(-1, "Deny", "POLICY_PARSE_ERROR", "", "", parsed_pol.error());
  }

  std::ostringstream stdin_buf;
  stdin_buf << std::cin.rdbuf();
  const std::string raw_in = stdin_buf.str();
  JsonNode root_node;
  ScopedJsonParser parser(raw_in);
  if (!parser.parse(root_node) || root_node.kind != JsonNode::Kind::Object) {
    return emit(-1, "Deny", "ERR_INVALID_HOOK_JSON", "", "",
                "stdin must be a valid RFC 8259 JSON object");
  }

  const JsonNode* input_obj = &root_node;
  if (auto ti = root_node.obj.find("tool_input");
      ti != root_node.obj.end() && ti->second.kind == JsonNode::Kind::Object) {
    input_obj = &ti->second;
  }
  std::string target_path = arg_str(*input_obj, "file_path");
  if (target_path.empty()) target_path = arg_str(*input_obj, "path");
  if (target_path.empty()) target_path = arg_str(*input_obj, "target_path");
  std::string cmd_str = arg_str(*input_obj, "command");
  if (cmd_str.empty()) cmd_str = arg_str(*input_obj, "cmd");

  if (!target_path.empty()) {
    fs::path canon;
    if (!jail.resolve(target_path, canon)) {
      return emit(-1, "Deny", "ERR_PATH_JAIL_VIOLATION", "", "",
                  "path is outside --root: " + target_path);
    }
    const std::string rel = jail.relative_posix(canon);
    if (canon.filename() == "axion_root.apl") {
      return emit(-1, "Deny", "ERR_AXION_POLICY_IMMUTABLE", "", rel, "axion_root.apl is immutable");
    }
    const PathCapResult pcap = evaluate_path_capability(policy_text, jail, canon);
    if (pcap.verdict == PathCapVerdict::Deny) {
      return emit(-1, "Deny", "ERR_POLICY_PATH_DENIED", pcap.matched_rule, rel, "");
    }
    if (pcap.verdict == PathCapVerdict::Defer) {
      return emit(0, "Defer", "ERR_POLICY_PATH_DEFERRED", pcap.matched_rule, rel, "");
    }
    if (pcap.verdict == PathCapVerdict::Allow || !pcap.has_allow_rules) {
      return emit(1, "Allow", "OK", pcap.matched_rule, rel, "");
    }
    return emit(-1, "Deny", "ERR_POLICY_PATH_DENIED", "", rel,
                "path does not match any allow-path rule");
  }

  if (!cmd_str.empty()) {
    const CmdCapResult ccap = evaluate_command_capability(policy_text, cmd_str);
    if (ccap.verdict == PathCapVerdict::Deny) {
      return emit(-1, "Deny", "ERR_POLICY_CMD_DENIED", ccap.matched_rule, "", "");
    }
    if (ccap.verdict == PathCapVerdict::Defer) {
      return emit(0, "Defer", "ERR_POLICY_CMD_DEFERRED", ccap.matched_rule, "", "");
    }
    if (ccap.verdict == PathCapVerdict::Allow || !ccap.has_allow_rules) {
      return emit(1, "Allow", "OK", ccap.matched_rule, "", "");
    }
    return emit(-1, "Deny", "ERR_POLICY_CMD_DENIED", "", "",
                "command does not match any allow-cmd rule");
  }

  return emit(-1, "Deny", "ERR_MISSING_HOOK_TARGET", "", "",
              "hook JSON must contain file_path/path or command/cmd");
}

}  // namespace t81::cli
