#include "cli/cli/core/mcp_internal/mcp_json.hpp"

#include <cctype>
#include <cerrno>
#include <cstdlib>
#include <cstring>

namespace t81::cli::mcp_detail {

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

bool ScopedJsonParser::parse(JsonNode& out) {
  skip_ws();
  if (!parse_val(out)) return false;
  skip_ws();
  return i_ == s_.size();
}

void ScopedJsonParser::skip_ws() {
  while (i_ < s_.size() &&
         (s_[i_] == ' ' || s_[i_] == '\t' || s_[i_] == '\r' || s_[i_] == '\n')) {
    ++i_;
  }
}

bool ScopedJsonParser::parse_hex4(uint16_t& out) {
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

bool ScopedJsonParser::parse_string(std::string& decoded, std::string& raw) {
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

bool ScopedJsonParser::parse_val(JsonNode& out, int depth) {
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

std::string arg_str(const JsonNode& obj, const std::string& key) {
  if (obj.kind != JsonNode::Kind::Object) return {};
  auto it = obj.obj.find(key);
  if (it == obj.obj.end() || it->second.kind != JsonNode::Kind::String) return {};
  return it->second.str;
}

bool arg_bool(const JsonNode& obj, const std::string& key, bool default_val) {
  if (obj.kind != JsonNode::Kind::Object) return default_val;
  auto it = obj.obj.find(key);
  if (it == obj.obj.end() || it->second.kind != JsonNode::Kind::Bool) return default_val;
  return it->second.str == "true";
}

bool arg_int64_strict(const JsonNode& obj, const std::string& key, int64_t& out,
                      int64_t default_val) {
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

std::string trim_ws(std::string s) {
  while (!s.empty() && (s.back() == '\n' || s.back() == '\r' || s.back() == ' ')) s.pop_back();
  return s;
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

}  // namespace t81::cli::mcp_detail
