#pragma once

#include <cstdint>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

namespace t81::cli::mcp_detail {

std::string json_escape_mcp(std::string_view input);
void append_utf8_codepoint(std::string& out, uint32_t cp);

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

  bool parse(JsonNode& out);

private:
  void skip_ws();
  bool parse_hex4(uint16_t& out);
  bool parse_string(std::string& decoded, std::string& raw);
  bool parse_val(JsonNode& out, int depth = 0);

  std::string_view s_;
  size_t i_ = 0;
};

std::string arg_str(const JsonNode& obj, const std::string& key);
bool arg_bool(const JsonNode& obj, const std::string& key, bool default_val = false);
bool arg_int64_strict(const JsonNode& obj, const std::string& key, int64_t& out,
                      int64_t default_val = 0);
bool env_compact_mode();
bool arg_double(const JsonNode& obj, const std::string& key, double default_val, double& out);
bool arg_u64(const JsonNode& obj, const std::string& key, uint64_t default_val, uint64_t& out);
std::string trim_ws(std::string s);
bool decode_hex_bytes(std::string_view hex, std::vector<uint8_t>& out);

}  // namespace t81::cli::mcp_detail
