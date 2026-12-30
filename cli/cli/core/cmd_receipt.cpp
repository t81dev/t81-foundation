#include "cli/cli/core/cmd_receipt.hpp"
#include "cli/cli/core/cmd_receipt_elevation.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <charconv>
#include <cstdint>
#include <cstdlib>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <optional>
#include <set>
#include <span>
#include <sstream>
#include <string>
#include <string_view>
#include <unordered_set>
#include <vector>

#include "crypto/ed25519_bundle.hpp"
#include "t81/canonfs/canon_driver.hpp"
#include "t81/canonfs/canon_types.hpp"
#include "t81/canonfs/storage_key.hpp"
#include "t81/crypto/sha3.hpp"

namespace fs = std::filesystem;

namespace {

std::string json_escape(std::string_view text) {
  std::string out;
  out.reserve(text.size() + 8);
  for (unsigned char c : text) {
    switch (c) {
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
        if (c < 0x20) {
          static constexpr char hex[] = "0123456789abcdef";
          out += "\\u00";
          out.push_back(hex[(c >> 4) & 0x0F]);
          out.push_back(hex[c & 0x0F]);
        } else {
          out.push_back(static_cast<char>(c));
        }
        break;
    }
  }
  return out;
}

struct ReceiptJsonNode {
  enum class Kind { Null, Bool, Number, String, Array, Object } kind = Kind::Null;
  std::string str;
  std::string raw;
  std::map<std::string, ReceiptJsonNode> obj;
  std::vector<ReceiptJsonNode> arr;
};

void append_receipt_utf8(std::string& out, uint32_t cp) {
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

class StrictReceiptJsonParser {
public:
  explicit StrictReceiptJsonParser(std::string_view src) : s_(src) {}

  bool parse(ReceiptJsonNode& out) {
    skip_ws();
    if (!parse_val(out, 0)) return false;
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
            append_receipt_utf8(decoded, cp);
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

  bool parse_number(ReceiptJsonNode& out) {
    const size_t start = i_;
    if (i_ < s_.size() && s_[i_] == '-') ++i_;
    if (i_ >= s_.size()) return false;
    if (s_[i_] == '0') {
      ++i_;
    } else if (s_[i_] >= '1' && s_[i_] <= '9') {
      while (i_ < s_.size() && std::isdigit(static_cast<unsigned char>(s_[i_]))) ++i_;
    } else {
      return false;
    }
    if (i_ < s_.size() && s_[i_] == '.') {
      ++i_;
      if (i_ >= s_.size() || !std::isdigit(static_cast<unsigned char>(s_[i_]))) return false;
      while (i_ < s_.size() && std::isdigit(static_cast<unsigned char>(s_[i_]))) ++i_;
    }
    if (i_ < s_.size() && (s_[i_] == 'e' || s_[i_] == 'E')) {
      ++i_;
      if (i_ < s_.size() && (s_[i_] == '+' || s_[i_] == '-')) ++i_;
      if (i_ >= s_.size() || !std::isdigit(static_cast<unsigned char>(s_[i_]))) return false;
      while (i_ < s_.size() && std::isdigit(static_cast<unsigned char>(s_[i_]))) ++i_;
    }
    out.kind = ReceiptJsonNode::Kind::Number;
    out.raw.assign(s_.substr(start, i_ - start));
    out.str = out.raw;
    return true;
  }

  bool parse_val(ReceiptJsonNode& out, int depth) {
    static constexpr int kMaxDepth = 64;
    if (depth > kMaxDepth) return false;
    skip_ws();
    if (i_ >= s_.size()) return false;
    const char c = s_[i_];
    if (c == '"') {
      out.kind = ReceiptJsonNode::Kind::String;
      return parse_string(out.str, out.raw);
    }
    if (c == '{') {
      out.kind = ReceiptJsonNode::Kind::Object;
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
        ReceiptJsonNode val;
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
      out.kind = ReceiptJsonNode::Kind::Array;
      const size_t start = i_++;
      skip_ws();
      if (i_ < s_.size() && s_[i_] == ']') {
        ++i_;
        out.raw.assign(s_.substr(start, i_ - start));
        return true;
      }
      while (true) {
        ReceiptJsonNode elem;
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
    if (s_.substr(i_).starts_with("true")) {
      i_ += 4;
      out.kind = ReceiptJsonNode::Kind::Bool;
      out.raw = out.str = "true";
      return true;
    }
    if (s_.substr(i_).starts_with("false")) {
      i_ += 5;
      out.kind = ReceiptJsonNode::Kind::Bool;
      out.raw = out.str = "false";
      return true;
    }
    if (s_.substr(i_).starts_with("null")) {
      i_ += 4;
      out.kind = ReceiptJsonNode::Kind::Null;
      out.raw = out.str = "null";
      return true;
    }
    return parse_number(out);
  }

  std::string_view s_;
  size_t i_ = 0;
};

std::string rjson_str(const ReceiptJsonNode& obj, const std::string& key) {
  if (obj.kind != ReceiptJsonNode::Kind::Object) return {};
  auto it = obj.obj.find(key);
  if (it == obj.obj.end() || it->second.kind != ReceiptJsonNode::Kind::String) return {};
  return it->second.str;
}

bool rjson_int_strict(const ReceiptJsonNode& obj, const std::string& key, int& out,
                      int default_val) {
  out = default_val;
  if (obj.kind != ReceiptJsonNode::Kind::Object) return false;
  auto it = obj.obj.find(key);
  if (it == obj.obj.end()) return true;
  if (it->second.kind != ReceiptJsonNode::Kind::Number) return false;
  int parsed = 0;
  const auto& r = it->second.raw;
  auto [ptr, ec] = std::from_chars(r.data(), r.data() + r.size(), parsed);
  if (ec != std::errc{} || ptr != r.data() + r.size()) return false;
  out = parsed;
  return true;
}

bool rjson_u64_strict(const ReceiptJsonNode& obj, const std::string& key,
                      std::optional<uint64_t>& out) {
  out.reset();
  if (obj.kind != ReceiptJsonNode::Kind::Object) return false;
  auto it = obj.obj.find(key);
  if (it == obj.obj.end()) return true;
  if (it->second.kind != ReceiptJsonNode::Kind::Number) return false;
  uint64_t parsed = 0;
  const auto& r = it->second.raw;
  if (r.empty() || r.front() == '-') return false;
  auto [ptr, ec] = std::from_chars(r.data(), r.data() + r.size(), parsed);
  if (ec != std::errc{} || ptr != r.data() + r.size()) return false;
  out = parsed;
  return true;
}

struct InspectedReceipt {
  std::string ref_hex;
  std::string tx_id;
  std::string agent_id;
  std::string action_type;
  std::string resolution;
  std::string verdict;
  int trit = -1;
  std::string code;
  std::string error_msg;
  std::string policy_sha;
  std::string state_a_ref;
  std::string state_c_ref;
  std::string commit_receipt;
  std::string parent_receipt_ref;
  std::string quarantine_ref;
  std::string public_key_pem;
  std::optional<std::array<uint8_t, 32>> public_key_bytes;
  bool parse_ok = false;
  bool ed25519_verified = false;
};

InspectedReceipt parse_and_verify_receipt(const std::string& ref_hex, const std::string& raw) {
  InspectedReceipt rec;
  rec.ref_hex = ref_hex;
  ReceiptJsonNode root;
  StrictReceiptJsonParser parser(raw);
  if (!parser.parse(root) || root.kind != ReceiptJsonNode::Kind::Object ||
      rjson_str(root, "schema") != "t81.provider.evidence.v1") {
    return rec;
  }
  const auto pay_it = root.obj.find("payload");
  if (pay_it == root.obj.end() || pay_it->second.kind != ReceiptJsonNode::Kind::Object) {
    return rec;
  }
  const ReceiptJsonNode& payload_node = pay_it->second;
  const auto auth_it = payload_node.obj.find("authority");
  const auto evid_it = payload_node.obj.find("evidence");
  const auto mean_it = payload_node.obj.find("meaning");
  if (auth_it == payload_node.obj.end() || auth_it->second.kind != ReceiptJsonNode::Kind::Object ||
      evid_it == payload_node.obj.end() || evid_it->second.kind != ReceiptJsonNode::Kind::Object ||
      mean_it == payload_node.obj.end() || mean_it->second.kind != ReceiptJsonNode::Kind::Object) {
    return rec;
  }
  const std::string sig_b64 = rjson_str(root, "ed25519_signature_b64");
  const std::string pub_pem = rjson_str(root, "public_key_pem");
  if (sig_b64.empty() || pub_pem.empty()) {
    return rec;
  }
  rec.public_key_pem = pub_pem;
  const ReceiptJsonNode& auth = auth_it->second;
  const ReceiptJsonNode& evid = evid_it->second;
  const ReceiptJsonNode& mean = mean_it->second;
  rec.tx_id = rjson_str(mean, "tx_id");
  rec.agent_id = rjson_str(mean, "agent_id");
  rec.action_type = rjson_str(mean, "action_type");
  rec.resolution = rjson_str(mean, "resolution");
  rec.verdict = rjson_str(auth, "verdict");
  const int fallback_trit = rec.verdict == "Allow" ? 1 : (rec.verdict == "Defer" ? 0 : -1);
  if (!rjson_int_strict(evid, "transition_verdict_trit", rec.trit, fallback_trit) ||
      rec.trit < -1 || rec.trit > 1) {
    return rec;
  }
  rec.code = rjson_str(evid, "code");
  if (rec.code.empty() && rec.verdict == "Allow") rec.code = "OK";
  rec.error_msg = rjson_str(evid, "error");
  rec.policy_sha = rjson_str(auth, "policy_sha3_512");
  rec.state_a_ref = rjson_str(evid, "state_a_ref");
  rec.state_c_ref = rjson_str(evid, "state_c_ref");
  rec.commit_receipt = rjson_str(evid, "commit_receipt");
  rec.parent_receipt_ref = rjson_str(evid, "parent_receipt_ref");
  rec.quarantine_ref = rjson_str(evid, "quarantine_canonfs_ref");
  rec.parse_ok = true;
  auto pub = t81::crypto::import_public_key_pem(pub_pem);
  if (pub.has_value()) {
    rec.public_key_bytes = *pub;
    rec.ed25519_verified = t81::crypto::verify_rfc00d4_payload_b64(*pub, payload_node.raw, sig_b64);
  }
  return rec;
}

}  // namespace

int run_receipt_command(const Args& args) {
  if (!args.command_args.empty() &&
      (args.command_args[0] == "grant-elevation" || args.command_args[0] == "revoke-elevation" ||
       args.command_args[0] == "verify-elevation" || args.command_args[0] == "verify-handoff" ||
       args.command_args[0] == "verify-envelope" || args.command_args[0] == "verify-packet")) {
    return t81::cli::run_receipt_elevation_command(args);
  }
  if (args.command_args.empty() ||
      (args.command_args[0] != "export" && args.command_args[0] != "inspect" &&
       args.command_args[0] != "diff" && args.command_args[0] != "approve" &&
       args.command_args[0] != "reject")) {
    std::cerr
        << "Usage:\n"
        << "  t81 receipt export --receipt <hex_ref> --out <dir> [--ledger <dir>] [--json]\n"
        << "  t81 receipt inspect [--ledger <dir>] [--bundle <dir>] [--receipt <hex_ref>]\n"
        << "                      [--quarantine <hex_ref>] [--dump-out <dir>] [--json]\n"
        << "  t81 receipt diff    --quarantine <hex_ref> --root <dir> [--ledger <dir>] "
           "[--json]\n"
        << "  t81 receipt approve --quarantine <hex_ref> --root <dir> [--ledger <dir>]\n"
        << "                      [--key <priv.pem>] [--approver <id>] [--reason <text>]\n"
        << "                      [--require-distinct-approver] [--json]\n"
        << "  t81 receipt reject  --quarantine <hex_ref> [--ledger <dir>]\n"
        << "                      [--key <priv.pem>] [--approver <id>] [--reason <text>]\n"
        << "                      [--require-distinct-approver] [--json]\n"
        << "  t81 receipt grant-elevation  --agent-id <id> --scope-glob <glob> --policy <apl>\n"
        << "                               [--ledger <dir>] [--key <priv.pem>] [--approver <id>]\n"
        << "                               [--max-uses <N>] [--expires-utc <iso>] [--json]\n"
        << "  t81 receipt revoke-elevation --grant-ref <hex_ref> [--ledger <dir>] [--key "
           "<priv.pem>]\n"
        << "                               [--approver <id>] [--reason <text>] [--json]\n"
        << "  t81 receipt verify-elevation --grant-ref <hex_ref> --policy <apl> [--ledger <dir>]\n"
        << "                               [--now-utc <iso>] [--json]\n"
        << "  t81 receipt verify-handoff   --bundle <handoff.json> --pubkey <key_id>=<pem>\n"
        << "                               [--keys <json>] [--policy <apl>] [--policy-mode <mode>] "
           "[--json]\n"
        << "  t81 receipt verify-envelope  --envelope <sig_envelope.json> --payload <file>\n"
        << "                               --pubkey <key_id>=<pem> [--keys <json>] [--policy "
           "<apl>]\n"
        << "                               [--policy-mode <mode>] [--json]\n"
        << "  t81 receipt verify-packet    --packet <dir> [--json]\n";
    return 1;
  }
  auto parse_hex_ref = [](const std::string& hex, t81::canonfs::CanonRef& out_ref) -> bool {
    if (hex.size() != 64) return false;
    auto nib = [](char c) -> int {
      if (c >= '0' && c <= '9') return c - '0';
      if (c >= 'a' && c <= 'f') return 10 + (c - 'a');
      if (c >= 'A' && c <= 'F') return 10 + (c - 'A');
      return -1;
    };
    for (size_t i = 0; i < 32; ++i) {
      int hi = nib(hex[2 * i]);
      int lo = nib(hex[2 * i + 1]);
      if (hi < 0 || lo < 0) return false;
      out_ref.hash.h.bytes[i] = static_cast<uint8_t>((hi << 4) | lo);
    }
    return true;
  };
  auto path_strictly_within_root = [](const fs::path& root_canon,
                                      const fs::path& candidate_canon) -> bool {
    const fs::path norm = candidate_canon.lexically_normal();
    if (norm == root_canon) return false;
    const fs::path rel_sub = norm.lexically_relative(root_canon);
    if (rel_sub.empty() || rel_sub.is_absolute()) return false;
    for (const auto& part : rel_sub) {
      if (part == ".." || part == ".") return false;
    }
    return true;
  };

  if (args.command_args[0] == "diff") {
    fs::path ledger_dir = ".t81_receipt_ledger";
    fs::path root_dir = fs::current_path();
    std::string quarantine_hex;
    bool json_out = false;
    for (size_t i = 1; i < args.command_args.size(); ++i) {
      const std::string& tok = args.command_args[i];
      if (tok == "--quarantine" && i + 1 < args.command_args.size()) {
        quarantine_hex = args.command_args[++i];
      } else if (tok == "--root" && i + 1 < args.command_args.size()) {
        root_dir = args.command_args[++i];
      } else if (tok == "--ledger" && i + 1 < args.command_args.size()) {
        ledger_dir = args.command_args[++i];
      } else if (tok == "--json") {
        json_out = true;
      } else {
        std::cerr << "t81 receipt diff: unknown argument '" << tok << "'\n";
        return 1;
      }
    }
    t81::canonfs::CanonRef qref{};
    if (!parse_hex_ref(quarantine_hex, qref)) {
      if (json_out) {
        std::cout << "{\"schema\":\"t81.receipt-diff.v1\",\"ok\":false,\"error\":\"invalid or "
                     "missing --quarantine 64-hex ref\"}\n";
      } else {
        std::cerr << "t81 receipt diff: --quarantine <64-hex> is required\n";
      }
      return 1;
    }
    auto ledger_drv = t81::canonfs::make_persistent_driver(ledger_dir);
    auto qobj = ledger_drv->read_object_bytes(qref);
    if (!qobj.has_value()) {
      if (json_out) {
        std::cout << "{\"schema\":\"t81.receipt-diff.v1\",\"ok\":false,\"error\":\"quarantine "
                     "manifest not found in ledger\"}\n";
      } else {
        std::cerr << "t81 receipt diff: quarantine manifest not found: " << quarantine_hex << "\n";
      }
      return 1;
    }
    std::string qraw(reinterpret_cast<const char*>(qobj->data()), qobj->size());
    ReceiptJsonNode qnode;
    StrictReceiptJsonParser qparser(qraw);
    if (!qparser.parse(qnode) || qnode.kind != ReceiptJsonNode::Kind::Object ||
        rjson_str(qnode, "schema") != "t81.quarantine.v1" || !qnode.obj.contains("entries") ||
        qnode.obj.at("entries").kind != ReceiptJsonNode::Kind::Array) {
      if (json_out) {
        std::cout << "{\"schema\":\"t81.receipt-diff.v1\",\"ok\":false,\"error\":\"invalid "
                     "quarantine manifest\"}\n";
      } else {
        std::cerr << "t81 receipt diff: invalid quarantine manifest\n";
      }
      return 1;
    }
    auto split_lines = [](const std::string& s) {
      std::vector<std::string> lines;
      std::istringstream iss(s);
      std::string ln;
      while (std::getline(iss, ln)) {
        if (!ln.empty() && ln.back() == '\r') ln.pop_back();
        lines.push_back(std::move(ln));
      }
      return lines;
    };
    auto blob_drv = t81::canonfs::make_persistent_driver(ledger_dir / "quarantine_blobs");
    std::string justification;
    std::vector<std::string> alternatives;
    if (auto adv_it = qnode.obj.find("agent_advisory");
        adv_it != qnode.obj.end() && adv_it->second.kind == ReceiptJsonNode::Kind::Object) {
      justification = rjson_str(adv_it->second, "justification");
      if (auto alt_it = adv_it->second.obj.find("alternatives");
          alt_it != adv_it->second.obj.end() &&
          alt_it->second.kind == ReceiptJsonNode::Kind::Array) {
        for (const auto& item : alt_it->second.arr) {
          if (item.kind == ReceiptJsonNode::Kind::String) alternatives.push_back(item.str);
        }
      }
    }
    struct DiffFileEntry {
      std::string rel_path;
      std::vector<std::string> diff_lines;
    };
    std::vector<DiffFileEntry> diffs;
    for (const auto& entry : qnode.obj.at("entries").arr) {
      if (entry.kind != ReceiptJsonNode::Kind::Object) continue;
      const std::string rel = rjson_str(entry, "relative_path");
      const std::string blob_hex = rjson_str(entry, "blob_canonfs_ref");
      t81::canonfs::CanonRef bref{};
      if (rel.empty() || !parse_hex_ref(blob_hex, bref)) continue;
      auto bobj = blob_drv->read_object_bytes(bref);
      if (!bobj.has_value()) continue;
      std::string cand_text(reinterpret_cast<const char*>(bobj->data()), bobj->size());
      std::string live_text;
      std::error_code rc_ec;
      const fs::path root_canon = fs::weakly_canonical(root_dir, rc_ec);
      const fs::path cand_canon = fs::weakly_canonical(root_dir / rel, rc_ec);
      if (!rc_ec && path_strictly_within_root(root_canon, cand_canon)) {
        std::ifstream ifs(cand_canon, std::ios::binary);
        if (ifs) {
          std::ostringstream ss;
          ss << ifs.rdbuf();
          live_text = ss.str();
        }
      }
      const auto live_lines = split_lines(live_text);
      const auto cand_lines = split_lines(cand_text);
      DiffFileEntry dfe;
      dfe.rel_path = rel;
      dfe.diff_lines.push_back("--- a/" + rel + " (live)");
      dfe.diff_lines.push_back("+++ b/" + rel + " (quarantined)");
      const size_t n = std::max(live_lines.size(), cand_lines.size());
      for (size_t li = 0; li < n; ++li) {
        const bool has_l = li < live_lines.size();
        const bool has_c = li < cand_lines.size();
        if (has_l && has_c && live_lines[li] == cand_lines[li]) {
          dfe.diff_lines.push_back(" " + live_lines[li]);
        } else {
          if (has_l) dfe.diff_lines.push_back("-" + live_lines[li]);
          if (has_c) dfe.diff_lines.push_back("+" + cand_lines[li]);
        }
      }
      diffs.push_back(std::move(dfe));
    }
    if (json_out) {
      std::cout << "{\"schema\":\"t81.receipt-diff.v1\",\"ok\":true,\"quarantine_canonfs_ref\":\""
                << json_escape(quarantine_hex) << "\",\"tx_id\":\""
                << json_escape(rjson_str(qnode, "tx_id")) << "\",\"agent_id\":\""
                << json_escape(rjson_str(qnode, "agent_id")) << "\"";
      if (!justification.empty() || !alternatives.empty()) {
        std::cout << ",\"agent_advisory\":{\"justification\":\"" << json_escape(justification)
                  << "\",\"alternatives\":[";
        for (size_t i = 0; i < alternatives.size(); ++i) {
          if (i > 0) std::cout << ",";
          std::cout << "\"" << json_escape(alternatives[i]) << "\"";
        }
        std::cout << "]}";
      }
      std::cout << ",\"files\":[";
      for (size_t i = 0; i < diffs.size(); ++i) {
        if (i > 0) std::cout << ",";
        std::cout << "{\"relative_path\":\"" << json_escape(diffs[i].rel_path)
                  << "\",\"diff_lines\":[";
        for (size_t j = 0; j < diffs[i].diff_lines.size(); ++j) {
          if (j > 0) std::cout << ",";
          std::cout << "\"" << json_escape(diffs[i].diff_lines[j]) << "\"";
        }
        std::cout << "]}";
      }
      std::cout << "]}\n";
    } else {
      std::cout << "T81 Quarantine Diff (" << quarantine_hex.substr(0, 16) << "...)\n";
      std::cout << "  tx=" << rjson_str(qnode, "tx_id") << " agent=" << rjson_str(qnode, "agent_id")
                << "\n";
      if (!justification.empty()) {
        std::cout << "  Agent justification: " << justification << "\n";
      }
      for (size_t i = 0; i < alternatives.size(); ++i) {
        std::cout << "  Alternative[" << i << "]: " << alternatives[i] << "\n";
      }
      for (const auto& d : diffs) {
        for (const auto& ln : d.diff_lines) std::cout << ln << "\n";
      }
      std::cout << "\nNext step:\n"
                << "  Approve: t81 receipt approve --quarantine " << quarantine_hex << " --root "
                << root_dir.string() << " --ledger " << ledger_dir.string() << "\n"
                << "  Reject:  t81 receipt reject  --quarantine " << quarantine_hex << " --ledger "
                << ledger_dir.string() << "\n";
    }
    return 0;
  }

  if (args.command_args[0] == "approve" || args.command_args[0] == "reject") {
    const bool is_approve = (args.command_args[0] == "approve");
    const std::string res_verb = is_approve ? "approved" : "rejected";
    fs::path ledger_dir = ".t81_receipt_ledger";
    fs::path root_dir;
    fs::path key_path;
    std::string quarantine_hex;
    std::string approver_id = "operator";
    std::string reason_text;
    bool require_distinct_approver = false;
    bool json_out = false;

    auto emit_resolve_err = [&](const std::string& code, const std::string& msg) -> int {
      if (json_out) {
        std::cout << "{\"schema\":\"t81.receipt-resolve.v1\",\"ok\":false,\"resolution\":\""
                  << res_verb << "\",\"trit\":-1,\"code\":\"" << json_escape(code)
                  << "\",\"error\":\"" << json_escape(msg) << "\",\"quarantine_canonfs_ref\":\""
                  << json_escape(quarantine_hex) << "\"}\n";
      } else {
        std::cerr << "t81 receipt " << args.command_args[0] << " failed [" << code << "]: " << msg
                  << "\n";
      }
      return 1;
    };

    for (size_t i = 1; i < args.command_args.size(); ++i) {
      const std::string& tok = args.command_args[i];
      if (tok == "--quarantine" && i + 1 < args.command_args.size()) {
        quarantine_hex = args.command_args[++i];
      } else if (tok == "--root" && i + 1 < args.command_args.size()) {
        root_dir = args.command_args[++i];
      } else if (tok == "--ledger" && i + 1 < args.command_args.size()) {
        ledger_dir = args.command_args[++i];
      } else if (tok == "--key" && i + 1 < args.command_args.size()) {
        key_path = args.command_args[++i];
      } else if (tok == "--approver" && i + 1 < args.command_args.size()) {
        approver_id = args.command_args[++i];
      } else if (tok == "--reason" && i + 1 < args.command_args.size()) {
        reason_text = args.command_args[++i];
      } else if (tok == "--require-distinct-approver") {
        require_distinct_approver = true;
      } else if (tok == "--json") {
        json_out = true;
      } else {
        return emit_resolve_err("ERR_INVALID_ARGS", "unknown argument '" + tok + "'");
      }
    }

    t81::canonfs::CanonRef q_canon_ref{};
    if (!parse_hex_ref(quarantine_hex, q_canon_ref)) {
      return emit_resolve_err("ERR_INVALID_ARGS",
                              "requires a valid 64-hex --quarantine CanonFS reference");
    }
    if (is_approve && root_dir.empty()) {
      return emit_resolve_err("ERR_INVALID_ARGS",
                              "t81 receipt approve requires --root <workspace_dir>");
    }

    t81::crypto::Ed25519KeyPair approver_kp{};
    if (!key_path.empty()) {
      std::ifstream kfs(key_path, std::ios::binary);
      if (!kfs) {
        return emit_resolve_err("ERR_INVALID_APPROVER_KEY",
                                "cannot open approver private key file: " + key_path.string());
      }
      std::ostringstream kss;
      kss << kfs.rdbuf();
      auto seed_opt = t81::crypto::import_private_key_pem(kss.str());
      if (!seed_opt.has_value()) {
        return emit_resolve_err("ERR_INVALID_APPROVER_KEY",
                                "invalid PKCS#8 Ed25519 private key PEM: " + key_path.string());
      }
      approver_kp = t81::crypto::ed25519_keypair_from_seed(*seed_opt);
    } else {
      approver_kp = t81::crypto::ed25519_generate_keypair();
    }

    const fs::path obj_dir = ledger_dir / "objects";
    std::error_code dir_check_ec;
    if (!fs::is_directory(obj_dir, dir_check_ec) || dir_check_ec) {
      return emit_resolve_err("ERR_LEDGER_CORRUPT",
                              "CanonFS receipt ledger objects directory not found");
    }

    auto drv = t81::canonfs::make_persistent_driver(ledger_dir);
    std::vector<fs::path> blk_files;
    {
      std::error_code it_ec;
      fs::directory_iterator dir_it(obj_dir, it_ec);
      if (it_ec) {
        return emit_resolve_err("ERR_LEDGER_CORRUPT",
                                "failed enumerating CanonFS receipt ledger: " + it_ec.message());
      }
      for (fs::directory_iterator end; dir_it != end;) {
        std::error_code entry_ec;
        const bool is_reg = dir_it->is_regular_file(entry_ec);
        if (entry_ec) {
          return emit_resolve_err("ERR_LEDGER_CORRUPT",
                                  "failed inspecting ledger entry: " + entry_ec.message());
        }
        if (is_reg && dir_it->path().extension() == ".blk") {
          blk_files.push_back(dir_it->path());
        }
        dir_it.increment(it_ec);
        if (it_ec) {
          return emit_resolve_err("ERR_LEDGER_CORRUPT",
                                  "failed enumerating ledger entries: " + it_ec.message());
        }
      }
    }
    std::sort(blk_files.begin(), blk_files.end());

    ReceiptJsonNode quarantine_node;
    bool found_quarantine = false;
    std::optional<InspectedReceipt> parent_receipt;
    bool parent_sig_corrupt = false;
    bool already_resolved = false;
    std::string existing_resolution_ref;
    for (const auto& blk : blk_files) {
      const std::string stem = blk.stem().string();
      auto parsed_hash = t81::canonfs::parse_storage_key_v1(stem);
      if (!parsed_hash.has_value()) continue;
      t81::canonfs::CanonRef ref{};
      ref.hash = *parsed_hash;
      const std::string ref_hex = stem.substr(3);
      auto obj = drv->read_object_bytes(ref);
      if (!obj.has_value()) {
        return emit_resolve_err("ERR_LEDGER_CORRUPT",
                                "CanonFS object integrity verification failed for " + ref_hex);
      }
      std::string raw(reinterpret_cast<const char*>(obj->data()), obj->size());
      ReceiptJsonNode obj_node;
      StrictReceiptJsonParser obj_parser(raw);
      if (!obj_parser.parse(obj_node) || obj_node.kind != ReceiptJsonNode::Kind::Object) {
        return emit_resolve_err("ERR_LEDGER_CORRUPT",
                                "malformed or non-JSON object in receipt ledger: " + ref_hex);
      }
      const std::string schema = rjson_str(obj_node, "schema");
      if (schema == "t81.quarantine.v1") {
        const auto ent_it = obj_node.obj.find("entries");
        if (ent_it == obj_node.obj.end() || ent_it->second.kind != ReceiptJsonNode::Kind::Array) {
          return emit_resolve_err("ERR_LEDGER_CORRUPT",
                                  "invalid quarantine manifest entries in ledger: " + ref_hex);
        }
        if (ref_hex == quarantine_hex) {
          found_quarantine = true;
          quarantine_node = std::move(obj_node);
        }
      } else if (schema == "t81.provider.evidence.v1" && obj_node.obj.contains("payload")) {
        InspectedReceipt rec = parse_and_verify_receipt(ref_hex, raw);
        if (!rec.parse_ok) {
          return emit_resolve_err("ERR_LEDGER_CORRUPT",
                                  "invalid receipt structure in ledger: " + ref_hex);
        }
        if (!rec.ed25519_verified) {
          if (rec.quarantine_ref == quarantine_hex && rec.trit == 0 &&
              rec.action_type != "receipt.resolve") {
            parent_sig_corrupt = true;
          } else {
            return emit_resolve_err(
                "ERR_LEDGER_CORRUPT",
                "Ed25519 signature verification failed for receipt in ledger: " + ref_hex);
          }
        } else if (rec.quarantine_ref == quarantine_hex) {
          if (rec.action_type == "receipt.resolve") {
            already_resolved = true;
            existing_resolution_ref = rec.ref_hex;
          } else if (rec.trit == 0 && !parent_receipt.has_value()) {
            parent_receipt = std::move(rec);
          }
        }
      } else if (schema == "t81.capability-elevation.v1" ||
                 schema == "t81.capability-revocation.v1") {
        const auto pay_it = obj_node.obj.find("payload");
        const std::string sig_b64 = rjson_str(obj_node, "ed25519_signature_b64");
        const std::string pub_pem = rjson_str(obj_node, "public_key_pem");
        bool elev_sig_ok = false;
        if (pay_it != obj_node.obj.end() && pay_it->second.kind == ReceiptJsonNode::Kind::Object &&
            !sig_b64.empty() && !pub_pem.empty()) {
          if (auto pub = t81::crypto::import_public_key_pem(pub_pem)) {
            elev_sig_ok =
                t81::crypto::verify_rfc00d4_payload_b64(*pub, pay_it->second.raw, sig_b64);
          }
        }
        if (!elev_sig_ok) {
          return emit_resolve_err(
              "ERR_LEDGER_CORRUPT",
              "Ed25519 signature verification failed for capability elevation object in ledger: " +
                  ref_hex);
        }
      } else {
        return emit_resolve_err("ERR_LEDGER_CORRUPT",
                                "unexpected object schema in receipt ledger: " + ref_hex);
      }
    }

    if (!found_quarantine) {
      return emit_resolve_err("ERR_QUARANTINE_NOT_FOUND",
                              "quarantine manifest not found in ledger: " + quarantine_hex);
    }
    if (parent_sig_corrupt || !parent_receipt.has_value() ||
        !parent_receipt->public_key_bytes.has_value()) {
      return emit_resolve_err(
          "ERR_PARENT_RECEIPT_INVALID",
          "no Ed25519-verified trit=0 parent receipt found for quarantine " + quarantine_hex);
    }
    if (already_resolved) {
      return emit_resolve_err("ERR_QUARANTINE_ALREADY_RESOLVED",
                              "quarantine " + quarantine_hex + " was already resolved by receipt " +
                                  existing_resolution_ref);
    }

    const bool distinct_approver = (approver_kp.public_key != *parent_receipt->public_key_bytes);
    if (require_distinct_approver && !distinct_approver) {
      return emit_resolve_err("ERR_APPROVER_SAME_AS_PROPOSER",
                              "approver Ed25519 public key matches proposing receipt key "
                              "(--require-distinct-approver)");
    }

    const std::string q_tx_id = rjson_str(quarantine_node, "tx_id");
    std::string state_a_ref = parent_receipt->state_a_ref;
    std::string state_c_ref;
    std::vector<std::string> promoted_paths;

    struct PromoteEntry {
      std::string relative_path;
      std::string before_sha;
      std::string after_sha;
      fs::path target_path;
      fs::path stage_path;
      fs::path bak_path;
      std::vector<uint8_t> live_bytes;
      std::vector<uint8_t> blob_bytes;
    };
    std::vector<PromoteEntry> promote_entries;

    auto write_bytes_file = [](const fs::path& dst, const std::vector<uint8_t>& bytes) -> bool {
      std::error_code st_ec;
      const fs::file_status st = fs::symlink_status(dst, st_ec);
      const bool not_found = (st.type() == fs::file_type::not_found) ||
                             (st_ec == std::errc::no_such_file_or_directory);
      if (!not_found && (fs::is_symlink(st) || fs::is_directory(st))) {
        return false;
      }
      std::ofstream ofs(dst, std::ios::binary | std::ios::trunc);
      if (!ofs) return false;
      if (!bytes.empty()) {
        ofs.write(reinterpret_cast<const char*>(bytes.data()),
                  static_cast<std::streamsize>(bytes.size()));
      }
      ofs.flush();
      return static_cast<bool>(ofs);
    };
    auto rollback_promoted = [&](size_t count) {
      for (size_t rb = 0; rb < count; ++rb) {
        const auto& e = promote_entries[rb];
        fs::path rb_tmp = e.target_path;
        rb_tmp += ".t81-rb.tmp";
        if (write_bytes_file(rb_tmp, e.live_bytes)) {
          std::error_code ren_ec;
          fs::rename(rb_tmp, e.target_path, ren_ec);
          if (ren_ec) {
            std::error_code rm_ec;
            fs::remove(rb_tmp, rm_ec);
            (void)write_bytes_file(e.target_path, e.live_bytes);
          }
        } else {
          (void)write_bytes_file(e.target_path, e.live_bytes);
        }
      }
    };

    if (is_approve) {
      std::error_code root_ec;
      const fs::path root_canon = fs::canonical(root_dir, root_ec);
      if (root_ec || !fs::is_directory(root_canon, root_ec) || root_ec) {
        return emit_resolve_err(
            "ERR_ROOT_ESCAPE",
            "cannot canonicalize --root workspace directory: " + root_dir.string());
      }

      const fs::path qblob_dir = ledger_dir / "quarantine_blobs";
      std::error_code qb_ec;
      if (!fs::is_directory(qblob_dir / "objects", qb_ec) || qb_ec) {
        return emit_resolve_err("ERR_QUARANTINE_BLOB_INVALID",
                                "CanonFS quarantine_blobs store not found in ledger");
      }
      auto blob_drv = t81::canonfs::make_persistent_driver(qblob_dir);
      if (!blob_drv) {
        return emit_resolve_err("ERR_QUARANTINE_BLOB_INVALID",
                                "CanonFS quarantine_blobs driver unavailable");
      }

      std::unordered_set<std::string> seen_rels;
      const auto& entries_arr = quarantine_node.obj.at("entries").arr;
      for (const auto& entry_node : entries_arr) {
        if (entry_node.kind != ReceiptJsonNode::Kind::Object) {
          return emit_resolve_err("ERR_QUARANTINE_BLOB_INVALID",
                                  "malformed entry object in quarantine manifest");
        }
        const std::string rel = rjson_str(entry_node, "relative_path");
        const std::string before_sha = rjson_str(entry_node, "before_sha3_512");
        const std::string after_sha = rjson_str(entry_node, "after_sha3_512");
        const std::string bref_hex = rjson_str(entry_node, "blob_canonfs_ref");
        std::optional<uint64_t> expected_size;
        if (!rjson_u64_strict(entry_node, "size_bytes", expected_size)) {
          return emit_resolve_err("ERR_QUARANTINE_BLOB_INVALID",
                                  "invalid size_bytes in quarantine manifest");
        }

        fs::path rel_p(rel);
        bool safe_rel = !rel.empty() && (rel.find('\0') == std::string::npos) &&
                        !rel_p.is_absolute() && !rel_p.has_root_name() &&
                        !rel_p.has_root_directory() && !before_sha.empty() && !after_sha.empty();
        std::vector<fs::path> rel_parts;
        for (const auto& part : rel_p) {
          if (part.empty() || part == ".." || part == ".") {
            safe_rel = false;
            break;
          }
          rel_parts.push_back(part);
        }
        if (rel_parts.empty()) safe_rel = false;
        t81::canonfs::CanonRef bref{};
        if (!safe_rel || !parse_hex_ref(bref_hex, bref)) {
          return emit_resolve_err("ERR_QUARANTINE_BLOB_INVALID",
                                  "unsafe relative_path or invalid blob ref in quarantine: " + rel);
        }
        if (!seen_rels.insert(rel).second) {
          return emit_resolve_err("ERR_QUARANTINE_BLOB_INVALID",
                                  "duplicate relative_path in quarantine manifest: " + rel);
        }
        auto bobj = blob_drv->read_object_bytes(bref);
        if (!bobj.has_value()) {
          return emit_resolve_err("ERR_QUARANTINE_BLOB_INVALID",
                                  "quarantined blob missing or corrupt: " + bref_hex);
        }
        if (expected_size.has_value() && *expected_size != bobj->size()) {
          return emit_resolve_err("ERR_QUARANTINE_BLOB_INVALID",
                                  "quarantined blob size mismatch for " + rel);
        }
        std::vector<uint8_t> blob_bytes(bobj->size());
        if (!bobj->empty()) {
          std::transform(bobj->begin(), bobj->end(), blob_bytes.begin(),
                         [](std::byte b) { return std::to_integer<uint8_t>(b); });
        }
        const std::string actual_blob_sha =
            "sha3-512:" + t81::crypto::sha3_512_hex(
                              std::span<const uint8_t>(blob_bytes.data(), blob_bytes.size()));
        if (actual_blob_sha != after_sha) {
          return emit_resolve_err("ERR_QUARANTINE_BLOB_INVALID",
                                  "quarantined blob SHA3-512 mismatch for " + rel);
        }

        // Strict --root confinement with zero symlinks on every intermediate component and
        // target.
        fs::path cur = root_canon;
        for (size_t pi = 0; pi + 1 < rel_parts.size(); ++pi) {
          cur /= rel_parts[pi];
          std::error_code st_ec;
          const fs::file_status st = fs::symlink_status(cur, st_ec);
          if (st_ec || fs::is_symlink(st) || !fs::is_directory(st)) {
            return emit_resolve_err(
                "ERR_ROOT_ESCAPE",
                "refusing symlink, missing, or non-directory component in target path: " + rel);
          }
        }
        const fs::path target_path = cur / rel_parts.back();
        {
          std::error_code dst_ec;
          const fs::file_status dst_st = fs::symlink_status(target_path, dst_ec);
          const bool dst_missing = (dst_st.type() == fs::file_type::not_found) ||
                                   (dst_ec == std::errc::no_such_file_or_directory);
          if (dst_missing) {
            return emit_resolve_err(
                "ERR_QUARANTINE_DRIFT",
                "live target file missing (drifted from State A before_sha3_512): " + rel);
          }
          if (dst_ec) {
            return emit_resolve_err("ERR_ROOT_ESCAPE",
                                    "failed inspecting live target path: " + dst_ec.message());
          }
          if (fs::is_symlink(dst_st) || !fs::is_regular_file(dst_st)) {
            return emit_resolve_err(
                "ERR_ROOT_ESCAPE",
                "refusing symlink or non-regular file at live target path: " + rel);
          }
          std::error_code can_ec;
          const fs::path target_canon = fs::canonical(target_path, can_ec);
          if (can_ec || !path_strictly_within_root(root_canon, target_canon)) {
            return emit_resolve_err("ERR_ROOT_ESCAPE",
                                    "target path escapes canonical --root: " + rel);
          }
        }

        // Multi-file CAS drift check against recorded before_sha3_512.
        std::vector<uint8_t> live_bytes;
        {
          std::ifstream lfs(target_path, std::ios::binary);
          if (!lfs) {
            return emit_resolve_err("ERR_QUARANTINE_DRIFT",
                                    "cannot read live target file for CAS check: " + rel);
          }
          lfs.seekg(0, std::ios::end);
          const std::streamoff sz = lfs.tellg();
          if (sz < 0) {
            return emit_resolve_err("ERR_QUARANTINE_DRIFT",
                                    "cannot determine size of live target file: " + rel);
          }
          lfs.seekg(0, std::ios::beg);
          live_bytes.resize(static_cast<size_t>(sz));
          if (sz > 0 && !lfs.read(reinterpret_cast<char*>(live_bytes.data()), sz)) {
            return emit_resolve_err("ERR_QUARANTINE_DRIFT",
                                    "failed reading live target file for CAS check: " + rel);
          }
        }
        const std::string live_sha =
            "sha3-512:" + t81::crypto::sha3_512_hex(
                              std::span<const uint8_t>(live_bytes.data(), live_bytes.size()));
        if (live_sha != before_sha) {
          return emit_resolve_err("ERR_QUARANTINE_DRIFT", "CAS precondition failed for '" + rel +
                                                              "': live SHA3-512 (" + live_sha +
                                                              ") != recorded before_sha3_512 (" +
                                                              before_sha + ")");
        }

        const std::string tag = quarantine_hex.substr(0, 12);
        fs::path stage_p = target_path;
        stage_p += ".t81-resolve-" + tag + ".stage";
        fs::path bak_p = target_path;
        bak_p += ".t81-resolve-" + tag + ".bak";
        promote_entries.push_back(PromoteEntry{rel, before_sha, after_sha, target_path, stage_p,
                                               bak_p, std::move(live_bytes),
                                               std::move(blob_bytes)});
      }

      if (promote_entries.empty()) {
        return emit_resolve_err("ERR_QUARANTINE_BLOB_INVALID",
                                "quarantine manifest contains zero entries");
      }

      auto compute_group_digest = [&](bool use_after) -> std::string {
        if (promote_entries.size() == 1) {
          return use_after ? promote_entries[0].after_sha : promote_entries[0].before_sha;
        }
        std::vector<std::string> lines;
        lines.reserve(promote_entries.size());
        for (const auto& e : promote_entries) {
          lines.push_back(e.relative_path + "|" + (use_after ? e.after_sha : e.before_sha));
        }
        std::sort(lines.begin(), lines.end());
        std::string concat;
        for (const auto& l : lines) concat += l + "\n";
        return "sha3-512:" + t81::crypto::sha3_512_hex(std::span<const uint8_t>(
                                 reinterpret_cast<const uint8_t*>(concat.data()), concat.size()));
      };
      state_a_ref = compute_group_digest(false);
      state_c_ref = compute_group_digest(true);

      auto cleanup_temp_files = [&]() {
        for (const auto& e : promote_entries) {
          std::error_code ec;
          fs::remove(e.stage_path, ec);
          fs::remove(e.bak_path, ec);
        }
      };

      // Phase 1: Stage all blobs and backups before mutating any live target.
      for (const auto& e : promote_entries) {
        if (!write_bytes_file(e.bak_path, e.live_bytes) ||
            !write_bytes_file(e.stage_path, e.blob_bytes)) {
          cleanup_temp_files();
          return emit_resolve_err(
              "ERR_PROMOTE_FAILED",
              "failed staging files for atomic promotion of " + e.relative_path);
        }
      }

      // Phase 2: Atomically promote every staged entry with all-or-nothing rollback.
      size_t promoted_count = 0;
      for (const auto& e : promote_entries) {
        std::error_code ren_ec;
        fs::rename(e.stage_path, e.target_path, ren_ec);
        if (ren_ec) {
          rollback_promoted(promoted_count);
          cleanup_temp_files();
          return emit_resolve_err(
              "ERR_PROMOTE_FAILED",
              "atomic rename failed for " + e.relative_path + ": " + ren_ec.message());
        }
        ++promoted_count;
      }
      cleanup_temp_files();

      // Phase 3: Read-back verification of every promoted target.
      for (const auto& e : promote_entries) {
        std::ifstream vfs(e.target_path, std::ios::binary);
        std::vector<uint8_t> vbytes;
        bool read_ok = static_cast<bool>(vfs);
        if (read_ok) {
          vfs.seekg(0, std::ios::end);
          const std::streamoff sz = vfs.tellg();
          if (sz < 0) {
            read_ok = false;
          } else {
            vfs.seekg(0, std::ios::beg);
            vbytes.resize(static_cast<size_t>(sz));
            if (sz > 0 && !vfs.read(reinterpret_cast<char*>(vbytes.data()), sz)) {
              read_ok = false;
            }
          }
        }
        const std::string vsha =
            read_ok ? ("sha3-512:" + t81::crypto::sha3_512_hex(
                                         std::span<const uint8_t>(vbytes.data(), vbytes.size())))
                    : std::string{};
        if (!read_ok || vsha != e.after_sha) {
          rollback_promoted(promote_entries.size());
          return emit_resolve_err("ERR_PROMOTE_FAILED",
                                  "post-commit SHA3-512 verification failed for " +
                                      e.relative_path + "; rolled back all entries");
        }
        promoted_paths.push_back(e.relative_path);
      }
    }

    // Phase 4: Seal chained RFC-00D4 Ed25519 child receipt in CanonFS.
    const int verdict_trit = is_approve ? 1 : -1;
    const std::string verdict_str = is_approve ? "Allow" : "Deny";
    const std::string res_code = is_approve ? "OK_QUARANTINE_APPROVED" : "ERR_QUARANTINE_REJECTED";
    const std::string meaning_json =
        "{\"action_type\":\"receipt.resolve\",\"agent_id\":\"" + json_escape(approver_id) +
        "\",\"quarantine_canonfs_ref\":\"" + quarantine_hex + "\",\"resolution\":\"" + res_verb +
        "\",\"source_plane\":\"operator_airlock\",\"target_plane\":\"" +
        (is_approve ? "deterministic" : "quarantine") + "\",\"transition_kind\":\"" +
        (is_approve ? "quarantine_approve" : "quarantine_reject") + "\",\"tx_id\":\"" +
        json_escape(q_tx_id) + "\"}";
    const std::string evidence_json =
        "{\"after_sha3_512\":" + (is_approve ? ("\"" + json_escape(state_c_ref) + "\"") : "null") +
        ",\"before_sha3_512\":\"" + json_escape(state_a_ref) + "\",\"code\":\"" + res_code +
        "\",\"error\":\"\",\"parent_receipt_ref\":\"" + json_escape(parent_receipt->ref_hex) +
        "\",\"quarantine_canonfs_ref\":\"" + quarantine_hex + "\",\"reason\":\"" +
        json_escape(reason_text) +
        "\",\"reproducibility_class\":\"deterministic\",\"resolution\":\"" + res_verb +
        "\",\"state_a_ref\":\"" + json_escape(state_a_ref) +
        "\",\"state_c_ref\":" + (is_approve ? ("\"" + json_escape(state_c_ref) + "\"") : "null") +
        ",\"transition_verdict_trit\":" + std::to_string(verdict_trit) + "}";
    const std::string authority_json =
        "{\"approver_id\":\"" + json_escape(approver_id) +
        "\",\"distinct_approver\":" + (distinct_approver ? "true" : "false") +
        ",\"policy_sha3_512\":\"" + json_escape(parent_receipt->policy_sha) + "\",\"verdict\":\"" +
        verdict_str + "\"}";

    const std::string payload =
        t81::crypto::rfc00d4_canonical_signing_payload(meaning_json, evidence_json, authority_json);
    const std::string sig_b64 =
        t81::crypto::sign_rfc00d4_payload_b64(approver_kp.seed, approver_kp.public_key, payload);
    const bool self_ok =
        t81::crypto::verify_rfc00d4_payload_b64(approver_kp.public_key, payload, sig_b64);
    const std::string pub_pem = t81::crypto::export_public_key_pem(approver_kp.public_key);
    const std::string sealed = "{\"schema\":\"t81.provider.evidence.v1\",\"payload\":" + payload +
                               ",\"ed25519_signature_b64\":\"" + sig_b64 +
                               "\",\"public_key_pem\":\"" + json_escape(pub_pem) + "\"}";
    std::vector<std::byte> raw_bytes(sealed.size());
    for (size_t bi = 0; bi < sealed.size(); ++bi) {
      raw_bytes[bi] = static_cast<std::byte>(static_cast<unsigned char>(sealed[bi]));
    }
    bool persist_ok = false;
    t81::canonfs::CanonRef written_ref{};
    if (self_ok) {
      auto wres = drv->write_object(t81::canonfs::ObjectType::RawBlock, raw_bytes);
      if (wres.has_value()) {
        written_ref = wres.value();
        auto rres = drv->read_object_bytes(written_ref);
        persist_ok = rres.has_value() && rres.value().size() == raw_bytes.size() &&
                     std::equal(rres.value().begin(), rres.value().end(), raw_bytes.begin());
      }
    }
    if (!persist_ok) {
      if (is_approve) {
        rollback_promoted(promote_entries.size());
      }
      return emit_resolve_err(
          "ERR_EVIDENCE_PERSIST_FAILED",
          "failed sealing or verifying resolution receipt in CanonFS; rolled back");
    }
    std::ostringstream ref_oss;
    ref_oss << std::hex << std::setfill('0');
    for (uint8_t b : written_ref.hash.h.bytes) {
      ref_oss << std::setw(2) << static_cast<unsigned>(b);
    }
    const std::string evidence_ref_hex = ref_oss.str();

    if (json_out) {
      std::cout << "{\"schema\":\"t81.receipt-resolve.v1\",\"ok\":true,\"resolution\":\""
                << res_verb << "\",\"trit\":" << verdict_trit << ",\"verdict\":\"" << verdict_str
                << "\",\"code\":\"" << res_code << "\",\"quarantine_canonfs_ref\":\""
                << quarantine_hex << "\",\"parent_receipt_ref\":\""
                << json_escape(parent_receipt->ref_hex) << "\",\"evidence_canonfs_ref\":\""
                << evidence_ref_hex << "\",\"ed25519_signature_b64\":\"" << sig_b64
                << "\",\"approver_id\":\"" << json_escape(approver_id)
                << "\",\"distinct_approver\":" << (distinct_approver ? "true" : "false")
                << ",\"state_a_ref\":\"" << json_escape(state_a_ref) << "\",\"state_c_ref\":"
                << (is_approve ? ("\"" + json_escape(state_c_ref) + "\"") : "null")
                << ",\"tx_id\":\"" << json_escape(q_tx_id) << "\"";
      if (is_approve) {
        std::cout << ",\"promoted_paths\":[";
        for (size_t i = 0; i < promoted_paths.size(); ++i) {
          if (i > 0) std::cout << ",";
          std::cout << "\"" << json_escape(promoted_paths[i]) << "\"";
        }
        std::cout << "]";
      }
      std::cout << "}\n";
    } else {
      std::cout << "Quarantine " << quarantine_hex.substr(0, 16) << "... " << res_verb
                << " (trit=" << (is_approve ? "+1" : "-1") << ")\n"
                << "  Parent Receipt: " << parent_receipt->ref_hex << "\n"
                << "  Child Receipt:  " << evidence_ref_hex << "\n"
                << "  Approver:       " << approver_id
                << (distinct_approver ? " (distinct key)" : " (same key as proposer)") << "\n";
      if (is_approve) {
        std::cout << "  Promoted Files: " << promoted_paths.size() << "\n";
      }
    }
    return 0;
  }

  if (args.command_args[0] == "inspect") {
    fs::path ledger_dir = ".t81_receipt_ledger";
    fs::path bundle_dir;
    fs::path dump_out_dir;
    std::string filter_receipt;
    std::string filter_quarantine;
    bool json_out = false;
    for (size_t i = 1; i < args.command_args.size(); ++i) {
      const std::string& tok = args.command_args[i];
      if (tok == "--ledger" && i + 1 < args.command_args.size()) {
        ledger_dir = args.command_args[++i];
      } else if (tok == "--bundle" && i + 1 < args.command_args.size()) {
        bundle_dir = args.command_args[++i];
      } else if (tok == "--receipt" && i + 1 < args.command_args.size()) {
        filter_receipt = args.command_args[++i];
      } else if (tok == "--quarantine" && i + 1 < args.command_args.size()) {
        filter_quarantine = args.command_args[++i];
      } else if (tok == "--dump-out" && i + 1 < args.command_args.size()) {
        dump_out_dir = args.command_args[++i];
      } else if (tok == "--json") {
        json_out = true;
      } else {
        std::cerr << "t81 receipt inspect: unknown argument '" << tok << "'\n";
        return 1;
      }
    }

    struct AuthenticatedQuarantine {
      std::string ref_hex;
      std::string raw_json;
      ReceiptJsonNode parsed;
    };

    std::vector<InspectedReceipt> all_receipts;
    std::vector<InspectedReceipt> receipts;
    std::vector<AuthenticatedQuarantine> quarantines;
    std::vector<std::string> dumped_files;
    int tamper_errors = 0;
    bool ledger_not_found = false;
    std::string mode = bundle_dir.empty() ? "ledger" : "bundle";
    std::string fail_reason;

    if (!bundle_dir.empty()) {
      auto read_text_file = [](const fs::path& p, std::string& out) -> bool {
        std::ifstream ifs(p, std::ios::binary);
        if (!ifs) return false;
        std::ostringstream ss;
        ss << ifs.rdbuf();
        out = ss.str();
        return true;
      };
      std::string bundle_raw, receipt_raw, manifest_raw;
      if (!read_text_file(bundle_dir / "bundle.json", bundle_raw) ||
          !read_text_file(bundle_dir / "receipt_raw.json", receipt_raw) ||
          !read_text_file(bundle_dir / "manifest.sha3-512", manifest_raw)) {
        ++tamper_errors;
        fail_reason = "missing bundle.json, receipt_raw.json, or manifest.sha3-512";
      } else {
        const std::string bundle_sha =
            "sha3-512:" +
            t81::crypto::sha3_512_hex(std::span<const uint8_t>(
                reinterpret_cast<const uint8_t*>(bundle_raw.data()), bundle_raw.size()));
        const std::string raw_sha =
            "sha3-512:" +
            t81::crypto::sha3_512_hex(std::span<const uint8_t>(
                reinterpret_cast<const uint8_t*>(receipt_raw.data()), receipt_raw.size()));
        const std::string expected_manifest =
            bundle_sha + "  bundle.json\n" + raw_sha + "  receipt_raw.json\n";
        if (manifest_raw != expected_manifest) {
          ++tamper_errors;
          fail_reason = "manifest.sha3-512 mismatch (bundle tampered)";
        }
        ReceiptJsonNode bundle_node;
        StrictReceiptJsonParser bundle_parser(bundle_raw);
        std::string rref;
        if (!bundle_parser.parse(bundle_node) ||
            bundle_node.kind != ReceiptJsonNode::Kind::Object ||
            rjson_str(bundle_node, "schema") != "t81.forensic-receipt-bundle.v1" ||
            rjson_str(bundle_node, "raw_sha3_512") != raw_sha ||
            !bundle_node.obj.contains("receipt") ||
            bundle_node.obj.at("receipt").kind != ReceiptJsonNode::Kind::Object) {
          ++tamper_errors;
          if (fail_reason.empty()) {
            fail_reason = "malformed or duplicate-key JSON in bundle.json";
          }
        } else {
          rref = rjson_str(bundle_node, "receipt_canonfs_ref");
          std::string trimmed_raw = receipt_raw;
          while (!trimmed_raw.empty() &&
                 (trimmed_raw.back() == '\n' || trimmed_raw.back() == '\r' ||
                  trimmed_raw.back() == ' ' || trimmed_raw.back() == '\t')) {
            trimmed_raw.pop_back();
          }
          if (bundle_node.obj.at("receipt").raw != trimmed_raw) {
            ++tamper_errors;
            if (fail_reason.empty()) {
              fail_reason = "bundle.json embedded receipt differs from receipt_raw.json";
            }
          }
        }
        InspectedReceipt rec = parse_and_verify_receipt(rref, receipt_raw);
        if (!rec.parse_ok) {
          ++tamper_errors;
          if (fail_reason.empty()) {
            fail_reason = "malformed or duplicate-key JSON in receipt_raw.json";
          }
        } else if (!rec.ed25519_verified) {
          ++tamper_errors;
          if (fail_reason.empty()) fail_reason = "Ed25519 signature verification failed";
        }
        all_receipts.push_back(rec);
        receipts.push_back(std::move(rec));
      }
    } else {
      const fs::path obj_dir = ledger_dir / "objects";
      std::error_code ec;
      if (!fs::is_directory(obj_dir, ec) || ec) {
        ledger_not_found = true;
        fail_reason = "CanonFS receipt ledger objects directory not found";
      } else {
        auto drv = t81::canonfs::make_persistent_driver(ledger_dir);
        std::vector<fs::path> blk_files;
        std::error_code dir_ec;
        fs::directory_iterator dir_it(obj_dir, dir_ec);
        if (dir_ec) {
          ++tamper_errors;
          fail_reason =
              "failed to enumerate CanonFS receipt ledger objects directory: " + dir_ec.message();
        } else {
          for (fs::directory_iterator end; dir_it != end;) {
            std::error_code entry_ec;
            const bool is_reg = dir_it->is_regular_file(entry_ec);
            if (entry_ec) {
              ++tamper_errors;
              fail_reason = "failed to inspect CanonFS receipt ledger entry: " + entry_ec.message();
              break;
            }
            if (is_reg && dir_it->path().extension() == ".blk") {
              blk_files.push_back(dir_it->path());
            }
            dir_it.increment(dir_ec);
            if (dir_ec) {
              ++tamper_errors;
              fail_reason =
                  "failed while enumerating CanonFS receipt ledger objects: " + dir_ec.message();
              break;
            }
          }
        }
        std::vector<AuthenticatedQuarantine> candidate_quarantines;
        std::unordered_set<std::string> verified_quarantine_refs;
        if (tamper_errors == 0) {
          std::sort(blk_files.begin(), blk_files.end());
          for (const auto& blk : blk_files) {
            const std::string stem = blk.stem().string();
            auto parsed_hash = t81::canonfs::parse_storage_key_v1(stem);
            if (!parsed_hash.has_value()) continue;
            t81::canonfs::CanonRef ref{};
            ref.hash = *parsed_hash;
            const std::string ref_hex = stem.substr(3);  // strip "h1-"
            auto obj = drv->read_object_bytes(ref);
            if (!obj.has_value()) {
              ++tamper_errors;
              fail_reason = "CanonFS object integrity verification failed for " + ref_hex;
              continue;
            }
            std::string raw(reinterpret_cast<const char*>(obj->data()), obj->size());
            ReceiptJsonNode obj_node;
            StrictReceiptJsonParser obj_parser(raw);
            if (!obj_parser.parse(obj_node) || obj_node.kind != ReceiptJsonNode::Kind::Object) {
              ++tamper_errors;
              if (fail_reason.empty()) {
                fail_reason = "malformed or non-JSON object in receipt ledger: " + ref_hex;
              }
              continue;
            }
            const std::string schema = rjson_str(obj_node, "schema");
            if (schema == "t81.provider.evidence.v1" && obj_node.obj.contains("payload")) {
              InspectedReceipt rec = parse_and_verify_receipt(ref_hex, raw);
              if (!rec.parse_ok) {
                ++tamper_errors;
                if (fail_reason.empty()) {
                  fail_reason = "invalid receipt structure in ledger: " + ref_hex;
                }
              } else if (rec.ed25519_verified && rec.trit == 0 &&
                         rec.action_type != "receipt.resolve" && !rec.quarantine_ref.empty()) {
                verified_quarantine_refs.insert(rec.quarantine_ref);
              }
              all_receipts.push_back(std::move(rec));
            } else if (schema == "t81.quarantine.v1") {
              const auto ent_it = obj_node.obj.find("entries");
              if (ent_it == obj_node.obj.end() ||
                  ent_it->second.kind != ReceiptJsonNode::Kind::Array) {
                ++tamper_errors;
                if (fail_reason.empty()) {
                  fail_reason = "invalid quarantine manifest entries in ledger: " + ref_hex;
                }
                continue;
              }
              candidate_quarantines.push_back(
                  AuthenticatedQuarantine{ref_hex, std::move(raw), std::move(obj_node)});
            } else if (schema == "t81.capability-elevation.v1" ||
                       schema == "t81.capability-revocation.v1") {
              const auto pay_it = obj_node.obj.find("payload");
              const std::string sig_b64 = rjson_str(obj_node, "ed25519_signature_b64");
              const std::string pub_pem = rjson_str(obj_node, "public_key_pem");
              bool elev_sig_ok = false;
              if (pay_it != obj_node.obj.end() &&
                  pay_it->second.kind == ReceiptJsonNode::Kind::Object && !sig_b64.empty() &&
                  !pub_pem.empty()) {
                if (auto pub = t81::crypto::import_public_key_pem(pub_pem)) {
                  elev_sig_ok =
                      t81::crypto::verify_rfc00d4_payload_b64(*pub, pay_it->second.raw, sig_b64);
                }
              }
              if (!elev_sig_ok) {
                ++tamper_errors;
                if (fail_reason.empty()) {
                  fail_reason =
                      "Ed25519 signature verification failed for RFC-00D9 object in ledger: " +
                      ref_hex;
                }
              }
            } else {
              ++tamper_errors;
              if (fail_reason.empty()) {
                fail_reason = "unexpected object schema in receipt ledger: " + ref_hex;
              }
            }
          }

          std::unordered_set<std::string> found_verified_quarantines;
          for (auto& cq : candidate_quarantines) {
            if (!verified_quarantine_refs.contains(cq.ref_hex)) {
              ++tamper_errors;
              if (fail_reason.empty()) {
                fail_reason =
                    "unauthenticated quarantine manifest in receipt ledger: " + cq.ref_hex;
              }
              continue;
            }
            found_verified_quarantines.insert(cq.ref_hex);
            if (filter_quarantine.empty() || filter_quarantine == cq.ref_hex) {
              quarantines.push_back(std::move(cq));
            }
          }
          for (const auto& vq : verified_quarantine_refs) {
            if (!found_verified_quarantines.contains(vq)) {
              ++tamper_errors;
              if (fail_reason.empty()) {
                fail_reason = "missing quarantine manifest referenced by verified receipt: " + vq;
              }
            }
          }
          for (const auto& rec : all_receipts) {
            if (filter_receipt.empty() || filter_receipt == rec.ref_hex) {
              receipts.push_back(rec);
            }
          }
          if (!filter_receipt.empty() && receipts.empty()) {
            ++tamper_errors;
            if (fail_reason.empty()) {
              fail_reason = "requested receipt not found in ledger: " + filter_receipt;
            }
          }
          if (!filter_quarantine.empty() && quarantines.empty()) {
            ++tamper_errors;
            if (fail_reason.empty()) {
              fail_reason = "requested quarantine manifest not found or unauthenticated: " +
                            filter_quarantine;
            }
          }
        }

        bool any_sig_fail = false;
        for (const auto& r : all_receipts) {
          if (!r.ed25519_verified) {
            any_sig_fail = true;
            break;
          }
        }

        if (!dump_out_dir.empty() && tamper_errors == 0 && !any_sig_fail) {
          const fs::path qblob_dir = ledger_dir / "quarantine_blobs";
          std::error_code qb_ec;
          if (!quarantines.empty() && (!fs::is_directory(qblob_dir / "objects", qb_ec) || qb_ec)) {
            ++tamper_errors;
            fail_reason = "CanonFS quarantine_blobs store not found in ledger";
          }
          std::unique_ptr<t81::canonfs::Driver> blob_drv;
          if (tamper_errors == 0 && !quarantines.empty()) {
            blob_drv = t81::canonfs::make_persistent_driver(qblob_dir);
          }
          std::error_code dump_ec;
          fs::create_directories(dump_out_dir, dump_ec);
          fs::path dump_root_canon;
          if (tamper_errors == 0) {
            if (dump_ec) {
              ++tamper_errors;
              fail_reason = "failed creating quarantine dump directory: " + dump_ec.message();
            } else {
              dump_root_canon = fs::canonical(dump_out_dir, dump_ec);
              if (dump_ec || !fs::is_directory(dump_root_canon, dump_ec) || dump_ec) {
                ++tamper_errors;
                fail_reason = "failed resolving quarantine dump directory: " + dump_ec.message();
              }
            }
          }
          for (const auto& qitem : quarantines) {
            if (tamper_errors > 0) break;
            const auto& entries_arr = qitem.parsed.obj.at("entries").arr;
            for (const auto& entry_node : entries_arr) {
              if (entry_node.kind != ReceiptJsonNode::Kind::Object) {
                ++tamper_errors;
                fail_reason = "invalid quarantine entry object in manifest " + qitem.ref_hex;
                break;
              }
              const std::string rel = rjson_str(entry_node, "relative_path");
              const std::string bref_hex = rjson_str(entry_node, "blob_canonfs_ref");
              const std::string after_sha = rjson_str(entry_node, "after_sha3_512");
              fs::path rel_p(rel);
              bool safe_rel = !rel.empty() && (rel.find('\0') == std::string::npos) &&
                              !rel_p.is_absolute() && !rel_p.has_root_name() &&
                              !rel_p.has_root_directory();
              std::vector<fs::path> rel_parts;
              for (const auto& part : rel_p) {
                if (part.empty() || part == ".." || part == ".") {
                  safe_rel = false;
                  break;
                }
                rel_parts.push_back(part);
              }
              if (rel_parts.empty()) safe_rel = false;
              t81::canonfs::CanonRef bref{};
              if (!safe_rel || !parse_hex_ref(bref_hex, bref) || after_sha.empty()) {
                ++tamper_errors;
                fail_reason =
                    "unsafe relative_path or invalid blob ref in quarantine " + qitem.ref_hex;
                break;
              }
              if (!blob_drv) {
                ++tamper_errors;
                fail_reason = "CanonFS quarantine_blobs driver unavailable";
                break;
              }
              auto bobj = blob_drv->read_object_bytes(bref);
              if (!bobj.has_value()) {
                ++tamper_errors;
                fail_reason = "quarantined blob missing or corrupt: " + bref_hex;
                break;
              }
              const std::string actual_sha =
                  "sha3-512:" + t81::crypto::sha3_512_hex(std::span<const uint8_t>(
                                    reinterpret_cast<const uint8_t*>(bobj->data()), bobj->size()));
              if (actual_sha != after_sha) {
                ++tamper_errors;
                fail_reason = "quarantined blob SHA3-512 mismatch for " + rel;
                break;
              }
              fs::path cur = dump_root_canon;
              bool confined_ok = true;
              for (size_t pi = 0; pi + 1 < rel_parts.size(); ++pi) {
                cur /= rel_parts[pi];
                std::error_code st_ec;
                const fs::file_status st = fs::symlink_status(cur, st_ec);
                const bool not_found = (st.type() == fs::file_type::not_found) ||
                                       (st_ec == std::errc::no_such_file_or_directory);
                if (st_ec && !not_found) {
                  confined_ok = false;
                  fail_reason = "failed inspecting quarantine output directory: " + st_ec.message();
                  break;
                }
                if (!not_found) {
                  if (fs::is_symlink(st) || !fs::is_directory(st)) {
                    confined_ok = false;
                    fail_reason = "refusing symlink or non-directory component in quarantine dump "
                                  "path: " +
                                  rel;
                    break;
                  }
                } else {
                  std::error_code mk_ec;
                  fs::create_directory(cur, mk_ec);
                  if (mk_ec) {
                    confined_ok = false;
                    fail_reason =
                        "failed creating quarantine output subdirectory: " + mk_ec.message();
                    break;
                  }
                }
              }
              const fs::path dst = cur / rel_parts.back();
              if (confined_ok) {
                std::error_code dst_st_ec;
                const fs::file_status dst_st = fs::symlink_status(dst, dst_st_ec);
                const bool dst_not_found = (dst_st.type() == fs::file_type::not_found) ||
                                           (dst_st_ec == std::errc::no_such_file_or_directory);
                if (dst_st_ec && !dst_not_found) {
                  confined_ok = false;
                  fail_reason =
                      "failed inspecting quarantine dump destination: " + dst_st_ec.message();
                } else if (!dst_not_found && (fs::is_symlink(dst_st) || fs::is_directory(dst_st))) {
                  confined_ok = false;
                  fail_reason =
                      "refusing symlink or directory destination in quarantine dump path: " + rel;
                }
              }
              if (confined_ok) {
                std::error_code can_ec;
                const fs::path dst_canon = fs::weakly_canonical(dst, can_ec);
                if (can_ec || !path_strictly_within_root(dump_root_canon, dst_canon)) {
                  confined_ok = false;
                  fail_reason = "quarantine dump destination escapes dump root: " + rel;
                }
              }
              if (!confined_ok) {
                ++tamper_errors;
                break;
              }
              std::ofstream ofs(dst, std::ios::binary | std::ios::trunc);
              if (!ofs) {
                ++tamper_errors;
                fail_reason = "failed writing quarantined file: " + dst.string();
                break;
              }
              if (!bobj->empty()) {
                ofs.write(reinterpret_cast<const char*>(bobj->data()),
                          static_cast<std::streamsize>(bobj->size()));
              }
              ofs.flush();
              if (!ofs) {
                ++tamper_errors;
                fail_reason = "failed flushing quarantined file: " + dst.string();
                break;
              }
              dumped_files.push_back(rel);
            }
          }
        }
      }
    }

    // Correlate quarantine manifests with child resolution receipts (fail-closed on conflict).
    struct QuarantineResolutionInfo {
      std::string state = "pending";
      std::string receipt_ref;
    };
    std::map<std::string, QuarantineResolutionInfo> q_resolutions;
    int pending_q = 0, approved_q = 0, rejected_q = 0;
    for (const auto& qitem : quarantines) {
      const std::string& qref = qitem.ref_hex;
      std::vector<const InspectedReceipt*> matches;
      for (const auto& r : all_receipts) {
        if (r.action_type == "receipt.resolve" && r.quarantine_ref == qref) {
          matches.push_back(&r);
        }
      }
      QuarantineResolutionInfo info;
      if (matches.empty()) {
        info.state = "pending";
        ++pending_q;
      } else if (matches.size() == 1 && matches[0]->ed25519_verified &&
                 !matches[0]->parent_receipt_ref.empty() &&
                 ((matches[0]->trit == 1 && matches[0]->resolution == "approved") ||
                  (matches[0]->trit == -1 && matches[0]->resolution == "rejected"))) {
        info.state = matches[0]->resolution;
        info.receipt_ref = matches[0]->ref_hex;
        if (info.state == "approved")
          ++approved_q;
        else
          ++rejected_q;
      } else {
        info.state = "conflict";
        if (!matches.empty()) info.receipt_ref = matches[0]->ref_hex;
        ++tamper_errors;
        if (fail_reason.empty()) {
          fail_reason = "conflicting or unverified resolution receipt for quarantine " + qref;
        }
      }
      q_resolutions[qref] = std::move(info);
    }

    int allow_cnt = 0, defer_cnt = 0, deny_cnt = 0, sig_ok = 0, sig_fail = 0;
    for (const auto& r : receipts) {
      if (r.trit == 1)
        ++allow_cnt;
      else if (r.trit == 0)
        ++defer_cnt;
      else
        ++deny_cnt;
      if (r.ed25519_verified)
        ++sig_ok;
      else
        ++sig_fail;
    }
    const bool all_ok = (!ledger_not_found && tamper_errors == 0 && sig_fail == 0);

    if (json_out) {
      std::cout << "{\"schema\":\"t81.receipt-inspect.v1\",\"ok\":" << (all_ok ? "true" : "false")
                << ",\"mode\":\"" << mode << "\"";
      if (!bundle_dir.empty()) {
        std::cout << ",\"bundle\":\"" << json_escape(bundle_dir.generic_string()) << "\"";
      } else {
        std::cout << ",\"ledger\":\"" << json_escape(ledger_dir.generic_string()) << "\"";
      }
      if (ledger_not_found) {
        std::cout << ",\"error_code\":\"ledger_not_found\"";
      }
      if (!fail_reason.empty()) {
        std::cout << ",\"error\":\"" << json_escape(fail_reason) << "\"";
      }
      std::cout << ",\"summary\":{\"total_receipts\":" << receipts.size()
                << ",\"allow_count\":" << allow_cnt << ",\"defer_count\":" << defer_cnt
                << ",\"deny_count\":" << deny_cnt << ",\"verified_signatures\":" << sig_ok
                << ",\"failed_signatures\":" << sig_fail
                << ",\"quarantine_count\":" << quarantines.size()
                << ",\"pending_quarantines\":" << pending_q
                << ",\"approved_quarantines\":" << approved_q
                << ",\"rejected_quarantines\":" << rejected_q
                << ",\"tamper_errors\":" << tamper_errors << "},\"receipts\":[";
      for (size_t i = 0; i < receipts.size(); ++i) {
        const auto& r = receipts[i];
        if (i > 0) std::cout << ",";
        std::cout << "{\"receipt_canonfs_ref\":\"" << json_escape(r.ref_hex) << "\",\"tx_id\":\""
                  << json_escape(r.tx_id) << "\",\"agent_id\":\"" << json_escape(r.agent_id)
                  << "\",\"action_type\":\"" << json_escape(r.action_type) << "\",\"resolution\":\""
                  << json_escape(r.resolution) << "\",\"verdict\":\"" << json_escape(r.verdict)
                  << "\",\"trit\":" << r.trit << ",\"code\":\"" << json_escape(r.code)
                  << "\",\"error\":\"" << json_escape(r.error_msg)
                  << "\",\"ed25519_verified\":" << (r.ed25519_verified ? "true" : "false")
                  << ",\"policy_sha3_512\":\"" << json_escape(r.policy_sha)
                  << "\",\"state_a_ref\":\"" << json_escape(r.state_a_ref) << "\",\"state_c_ref\":"
                  << (r.state_c_ref.empty() ? "null" : ("\"" + json_escape(r.state_c_ref) + "\""))
                  << ",\"commit_receipt\":\"" << json_escape(r.commit_receipt)
                  << "\",\"parent_receipt_ref\":\"" << json_escape(r.parent_receipt_ref)
                  << "\",\"quarantine_canonfs_ref\":\"" << json_escape(r.quarantine_ref) << "\"}";
      }
      std::cout << "],\"quarantines\":[";
      for (size_t i = 0; i < quarantines.size(); ++i) {
        if (i > 0) std::cout << ",";
        const std::string& qref = quarantines[i].ref_hex;
        const std::string& qraw = quarantines[i].raw_json;
        const auto& qinfo = q_resolutions[qref];
        const std::string res_fields = "\"resolution_state\":\"" + json_escape(qinfo.state) +
                                       "\",\"resolution_receipt_ref\":\"" +
                                       json_escape(qinfo.receipt_ref) + "\"";
        if (!qraw.empty() && qraw.front() == '{') {
          std::cout << "{\"quarantine_canonfs_ref\":\"" << json_escape(qref) << "\"," << res_fields
                    << "," << qraw.substr(1);
        } else {
          std::cout << "{\"quarantine_canonfs_ref\":\"" << json_escape(qref) << "\"," << res_fields
                    << "}";
        }
      }
      std::cout << "]";
      if (!dumped_files.empty()) {
        std::cout << ",\"dumped_files\":[";
        for (size_t i = 0; i < dumped_files.size(); ++i) {
          if (i > 0) std::cout << ",";
          std::cout << "\"" << json_escape(dumped_files[i]) << "\"";
        }
        std::cout << "]";
      }
      std::cout << "}\n";
    } else {
      std::cout << "T81 Receipt & Airlock Inspector (" << mode
                << "): " << (all_ok ? "ALL VERIFIED" : "VERIFICATION FAILED") << "\n";
      if (!fail_reason.empty()) std::cout << "  Error: " << fail_reason << "\n";
      std::cout << "  Receipts:   " << receipts.size() << " (+1 Allow: " << allow_cnt
                << ", 0 Defer: " << defer_cnt << ", -1 Deny: " << deny_cnt << ")\n"
                << "  Signatures: " << sig_ok << " verified, " << sig_fail << " failed\n"
                << "  Quarantine: " << quarantines.size() << " manifest(s) (pending: " << pending_q
                << ", approved: " << approved_q << ", rejected: " << rejected_q << ")\n";
      for (const auto& r : receipts) {
        const char* tlabel = (r.trit == 1) ? "+1" : (r.trit == 0 ? " 0" : "-1");
        std::cout << "  [" << tlabel << " " << r.verdict
                  << " | sig=" << (r.ed25519_verified ? "OK" : "FAIL") << "] tx=" << r.tx_id
                  << " agent=" << r.agent_id << " code=" << r.code
                  << " ref=" << r.ref_hex.substr(0, std::min<size_t>(16, r.ref_hex.size()))
                  << "...";
        if (!r.quarantine_ref.empty()) {
          std::cout << " quarantine=" << r.quarantine_ref.substr(0, 16) << "...";
          auto qit = q_resolutions.find(r.quarantine_ref);
          if (qit != q_resolutions.end()) {
            std::cout << " [" << qit->second.state << "]";
          }
        }
        std::cout << "\n";
      }
    }
    return all_ok ? 0 : 1;
  }

  std::string receipt_hex;
  fs::path ledger_dir = ".t81_receipt_ledger";
  fs::path out_dir = args.output.value_or(fs::path{});
  bool json_out = false;
  for (size_t i = 1; i < args.command_args.size(); ++i) {
    const std::string& tok = args.command_args[i];
    if (tok == "--receipt" && i + 1 < args.command_args.size()) {
      receipt_hex = args.command_args[++i];
    } else if (tok == "--ledger" && i + 1 < args.command_args.size()) {
      ledger_dir = args.command_args[++i];
    } else if (tok == "--out" && i + 1 < args.command_args.size()) {
      out_dir = args.command_args[++i];
    } else if (tok == "--json") {
      json_out = true;
    } else {
      std::cerr << "t81 receipt export: unknown argument '" << tok << "'\n";
      return 1;
    }
  }
  if (receipt_hex.size() != 64 || out_dir.empty()) {
    std::cerr << "t81 receipt export requires 64-hex --receipt and --out <dir>\n";
    return 1;
  }
  t81::canonfs::CanonRef ref{};
  if (!parse_hex_ref(receipt_hex, ref)) {
    std::cerr << "t81 receipt export: invalid hex in --receipt\n";
    return 1;
  }
  auto drv = t81::canonfs::make_persistent_driver(ledger_dir);
  auto obj = drv->read_object_bytes(ref);
  if (!obj.has_value()) {
    std::cerr << "t81 receipt export: receipt not found in CanonFS ledger\n";
    return 1;
  }
  std::string raw(reinterpret_cast<const char*>(obj->data()), obj->size());
  const std::string raw_sha =
      "sha3-512:" + t81::crypto::sha3_512_hex(std::span<const uint8_t>(
                        reinterpret_cast<const uint8_t*>(raw.data()), raw.size()));
  ReceiptJsonNode exp_root;
  StrictReceiptJsonParser exp_parser(raw);
  bool ed25519_ok = false;
  if (exp_parser.parse(exp_root) && exp_root.kind == ReceiptJsonNode::Kind::Object &&
      rjson_str(exp_root, "schema") == "t81.provider.evidence.v1") {
    const auto pay_it = exp_root.obj.find("payload");
    const std::string sig_b64 = rjson_str(exp_root, "ed25519_signature_b64");
    const std::string pub_pem = rjson_str(exp_root, "public_key_pem");
    if (pay_it != exp_root.obj.end() && pay_it->second.kind == ReceiptJsonNode::Kind::Object &&
        !pub_pem.empty() && !sig_b64.empty()) {
      auto pub = t81::crypto::import_public_key_pem(pub_pem);
      if (pub.has_value()) {
        ed25519_ok = t81::crypto::verify_rfc00d4_payload_b64(*pub, pay_it->second.raw, sig_b64);
      }
    }
  }
  if (!ed25519_ok) {
    std::cerr << "t81 receipt export: fail-closed Ed25519 verification failed\n";
    return 1;
  }
  std::error_code ec;
  fs::create_directories(out_dir, ec);
  auto atomic_write = [&](const fs::path& dst, const std::string& content) -> bool {
    fs::path tmp = dst;
    tmp += ".tmp";
    {
      std::ofstream ofs(tmp, std::ios::binary | std::ios::trunc);
      if (!ofs) return false;
      ofs.write(content.data(), static_cast<std::streamsize>(content.size()));
      ofs.flush();
      if (!ofs) return false;
    }
    std::error_code rec;
    fs::rename(tmp, dst, rec);
    if (rec) {
      fs::remove(tmp, rec);
      return false;
    }
    return true;
  };
  const std::string bundle_json =
      "{\"schema\":\"t81.forensic-receipt-bundle.v1\",\"receipt_canonfs_ref\":\"" + receipt_hex +
      "\",\"raw_sha3_512\":\"" + raw_sha + "\",\"ed25519_verified\":true,\"receipt\":" + raw +
      "}\n";
  const std::string bundle_sha =
      "sha3-512:" + t81::crypto::sha3_512_hex(std::span<const uint8_t>(
                        reinterpret_cast<const uint8_t*>(bundle_json.data()), bundle_json.size()));
  if (!atomic_write(out_dir / "receipt_raw.json", raw) ||
      !atomic_write(out_dir / "bundle.json", bundle_json) ||
      !atomic_write(out_dir / "manifest.sha3-512",
                    bundle_sha + "  bundle.json\n" + raw_sha + "  receipt_raw.json\n")) {
    std::cerr << "t81 receipt export: atomic write failed\n";
    return 1;
  }
  if (json_out) {
    std::cout << "{\"ok\":true,\"receipt_canonfs_ref\":\"" << receipt_hex
              << "\",\"ed25519_verified\":true,\"bundle_sha3_512\":\"" << bundle_sha
              << "\",\"out_dir\":\"" << out_dir.generic_string() << "\"}\n";
  } else {
    std::cout << "Exported verified RFC-00D4 forensic bundle to " << out_dir.string() << " ("
              << bundle_sha << ")\n";
  }
  return 0;
}

ReceiptLedgerInspectResult inspect_receipt_ledger_readonly(const std::filesystem::path& ledger_dir,
                                                           const ReceiptLedgerFilter& filter) {
  const std::string& filter_receipt = filter.receipt_ref;
  const std::string& filter_quarantine = filter.quarantine_ref;
  namespace fs = std::filesystem;
  ReceiptLedgerInspectResult out;

  struct AuthenticatedQuarantine {
    std::string ref_hex;
    std::string raw_json;
  };

  std::vector<InspectedReceipt> all_receipts;
  std::vector<InspectedReceipt> receipts;
  std::vector<AuthenticatedQuarantine> quarantines;
  int tamper_errors = 0;
  bool ledger_not_found = false;
  std::string fail_reason;

  const fs::path obj_dir = ledger_dir / "objects";
  std::error_code ec;
  if (!fs::is_directory(obj_dir, ec) || ec) {
    ledger_not_found = true;
    fail_reason = "CanonFS receipt ledger objects directory not found";
  } else {
    auto drv = t81::canonfs::make_persistent_driver(ledger_dir);
    std::vector<fs::path> blk_files;
    std::error_code dir_ec;
    fs::directory_iterator dir_it(obj_dir, dir_ec);
    if (dir_ec) {
      ++tamper_errors;
      fail_reason =
          "failed to enumerate CanonFS receipt ledger objects directory: " + dir_ec.message();
    } else {
      for (fs::directory_iterator end; dir_it != end;) {
        std::error_code entry_ec;
        const bool is_reg = dir_it->is_regular_file(entry_ec);
        if (entry_ec) {
          ++tamper_errors;
          fail_reason = "failed to inspect CanonFS receipt ledger entry: " + entry_ec.message();
          break;
        }
        if (is_reg && dir_it->path().extension() == ".blk") {
          blk_files.push_back(dir_it->path());
        }
        dir_it.increment(dir_ec);
        if (dir_ec) {
          ++tamper_errors;
          fail_reason =
              "failed while enumerating CanonFS receipt ledger objects: " + dir_ec.message();
          break;
        }
      }
    }

    std::vector<AuthenticatedQuarantine> candidate_quarantines;
    std::unordered_set<std::string> verified_quarantine_refs;
    if (tamper_errors == 0) {
      std::sort(blk_files.begin(), blk_files.end());
      for (const auto& blk : blk_files) {
        const std::string stem = blk.stem().string();
        auto parsed_hash = t81::canonfs::parse_storage_key_v1(stem);
        if (!parsed_hash.has_value()) continue;
        t81::canonfs::CanonRef ref{};
        ref.hash = *parsed_hash;
        const std::string ref_hex = stem.substr(3);  // strip "h1-"
        auto obj = drv->read_object_bytes(ref);
        if (!obj.has_value()) {
          ++tamper_errors;
          fail_reason = "CanonFS object integrity verification failed for " + ref_hex;
          continue;
        }
        std::string raw(reinterpret_cast<const char*>(obj->data()), obj->size());
        ReceiptJsonNode obj_node;
        StrictReceiptJsonParser obj_parser(raw);
        if (!obj_parser.parse(obj_node) || obj_node.kind != ReceiptJsonNode::Kind::Object) {
          ++tamper_errors;
          if (fail_reason.empty()) {
            fail_reason = "malformed or non-JSON object in receipt ledger: " + ref_hex;
          }
          continue;
        }
        const std::string schema = rjson_str(obj_node, "schema");
        if (schema == "t81.provider.evidence.v1" && obj_node.obj.contains("payload")) {
          InspectedReceipt rec = parse_and_verify_receipt(ref_hex, raw);
          if (!rec.parse_ok) {
            ++tamper_errors;
            if (fail_reason.empty()) {
              fail_reason = "invalid receipt structure in ledger: " + ref_hex;
            }
          } else if (rec.ed25519_verified && rec.trit == 0 &&
                     rec.action_type != "receipt.resolve" && !rec.quarantine_ref.empty()) {
            verified_quarantine_refs.insert(rec.quarantine_ref);
          }
          all_receipts.push_back(std::move(rec));
        } else if (schema == "t81.quarantine.v1") {
          const auto ent_it = obj_node.obj.find("entries");
          if (ent_it == obj_node.obj.end() || ent_it->second.kind != ReceiptJsonNode::Kind::Array) {
            ++tamper_errors;
            if (fail_reason.empty()) {
              fail_reason = "invalid quarantine manifest entries in ledger: " + ref_hex;
            }
            continue;
          }
          candidate_quarantines.push_back(AuthenticatedQuarantine{ref_hex, std::move(raw)});
        } else if (schema == "t81.capability-elevation.v1" ||
                   schema == "t81.capability-revocation.v1") {
          const auto pay_it = obj_node.obj.find("payload");
          const std::string sig_b64 = rjson_str(obj_node, "ed25519_signature_b64");
          const std::string pub_pem = rjson_str(obj_node, "public_key_pem");
          bool elev_sig_ok = false;
          if (pay_it != obj_node.obj.end() &&
              pay_it->second.kind == ReceiptJsonNode::Kind::Object && !sig_b64.empty() &&
              !pub_pem.empty()) {
            if (auto pub = t81::crypto::import_public_key_pem(pub_pem)) {
              elev_sig_ok =
                  t81::crypto::verify_rfc00d4_payload_b64(*pub, pay_it->second.raw, sig_b64);
            }
          }
          if (!elev_sig_ok) {
            ++tamper_errors;
            if (fail_reason.empty()) {
              fail_reason =
                  "Ed25519 signature verification failed for RFC-00D9 object in ledger: " + ref_hex;
            }
          }
        } else {
          ++tamper_errors;
          if (fail_reason.empty()) {
            fail_reason = "unexpected object schema in receipt ledger: " + ref_hex;
          }
        }
      }

      std::unordered_set<std::string> found_verified_quarantines;
      for (auto& cq : candidate_quarantines) {
        if (!verified_quarantine_refs.contains(cq.ref_hex)) {
          ++tamper_errors;
          if (fail_reason.empty()) {
            fail_reason = "unauthenticated quarantine manifest in receipt ledger: " + cq.ref_hex;
          }
          continue;
        }
        found_verified_quarantines.insert(cq.ref_hex);
        if (filter_quarantine.empty() || filter_quarantine == cq.ref_hex) {
          quarantines.push_back(std::move(cq));
        }
      }
      for (const auto& vq : verified_quarantine_refs) {
        if (!found_verified_quarantines.contains(vq)) {
          ++tamper_errors;
          if (fail_reason.empty()) {
            fail_reason = "missing quarantine manifest referenced by verified receipt: " + vq;
          }
        }
      }
      for (const auto& rec : all_receipts) {
        if (!filter_receipt.empty() && filter_receipt != rec.ref_hex) continue;
        if (!filter.agent_id.empty() && filter.agent_id != rec.agent_id) continue;
        if (!filter.verdict.empty() && filter.verdict != rec.verdict) continue;
        if (filter.trit >= -1 && filter.trit <= 1 && filter.trit != rec.trit) continue;
        receipts.push_back(rec);
        if (filter.limit > 0 && static_cast<int>(receipts.size()) >= filter.limit) break;
      }
      if (!filter_receipt.empty() && receipts.empty()) {
        ++tamper_errors;
        if (fail_reason.empty()) {
          fail_reason = "requested receipt not found in ledger: " + filter_receipt;
        }
      }
      if (!filter_quarantine.empty() && quarantines.empty()) {
        ++tamper_errors;
        if (fail_reason.empty()) {
          fail_reason = "requested quarantine manifest not found in ledger: " + filter_quarantine;
        }
      }
    }
  }

  struct QuarantineResolutionInfo {
    std::string state = "pending";
    std::string receipt_ref;
  };
  std::map<std::string, QuarantineResolutionInfo> q_resolutions;
  int pending_q = 0, approved_q = 0, rejected_q = 0;
  for (const auto& qitem : quarantines) {
    const std::string& qref = qitem.ref_hex;
    std::vector<const InspectedReceipt*> matches;
    for (const auto& r : all_receipts) {
      if (r.action_type == "receipt.resolve" && r.quarantine_ref == qref) {
        matches.push_back(&r);
      }
    }
    QuarantineResolutionInfo info;
    if (matches.empty()) {
      info.state = "pending";
      ++pending_q;
    } else if (matches.size() == 1 && matches[0]->ed25519_verified &&
               !matches[0]->parent_receipt_ref.empty() &&
               ((matches[0]->trit == 1 && matches[0]->resolution == "approved") ||
                (matches[0]->trit == -1 && matches[0]->resolution == "rejected"))) {
      info.state = matches[0]->resolution;
      info.receipt_ref = matches[0]->ref_hex;
      if (info.state == "approved")
        ++approved_q;
      else
        ++rejected_q;
    } else {
      info.state = "conflict";
      if (!matches.empty()) info.receipt_ref = matches[0]->ref_hex;
      ++tamper_errors;
      if (fail_reason.empty()) {
        fail_reason = "conflicting or unverified resolution receipt for quarantine " + qref;
      }
    }
    q_resolutions[qref] = std::move(info);
  }

  int allow_cnt = 0, defer_cnt = 0, deny_cnt = 0, sig_ok = 0, sig_fail = 0;
  for (const auto& r : receipts) {
    if (r.trit == 1)
      ++allow_cnt;
    else if (r.trit == 0)
      ++defer_cnt;
    else
      ++deny_cnt;
    if (r.ed25519_verified)
      ++sig_ok;
    else
      ++sig_fail;
  }

  const bool all_ok = (!ledger_not_found && tamper_errors == 0 && sig_fail == 0);
  std::ostringstream oss;
  oss << "{\"schema\":\"t81.receipt-inspect.v1\",\"ok\":" << (all_ok ? "true" : "false")
      << ",\"mode\":\"ledger\",\"ledger\":\"" << json_escape(ledger_dir.generic_string()) << "\"";
  if (ledger_not_found) {
    oss << ",\"error_code\":\"ledger_not_found\"";
  }
  if (!fail_reason.empty()) {
    oss << ",\"error\":\"" << json_escape(fail_reason) << "\"";
  }
  oss << ",\"summary\":{\"total_receipts\":" << receipts.size() << ",\"allow_count\":" << allow_cnt
      << ",\"defer_count\":" << defer_cnt << ",\"deny_count\":" << deny_cnt
      << ",\"verified_signatures\":" << sig_ok << ",\"failed_signatures\":" << sig_fail
      << ",\"quarantine_count\":" << quarantines.size() << ",\"pending_quarantines\":" << pending_q
      << ",\"approved_quarantines\":" << approved_q << ",\"rejected_quarantines\":" << rejected_q
      << ",\"tamper_errors\":" << tamper_errors << "},\"receipts\":[";
  for (size_t i = 0; i < receipts.size(); ++i) {
    const auto& r = receipts[i];
    if (i > 0) oss << ",";
    oss << "{\"receipt_canonfs_ref\":\"" << json_escape(r.ref_hex) << "\",\"tx_id\":\""
        << json_escape(r.tx_id) << "\",\"agent_id\":\"" << json_escape(r.agent_id)
        << "\",\"action_type\":\"" << json_escape(r.action_type) << "\",\"resolution\":\""
        << json_escape(r.resolution) << "\",\"verdict\":\"" << json_escape(r.verdict)
        << "\",\"trit\":" << r.trit << ",\"code\":\"" << json_escape(r.code) << "\",\"error\":\""
        << json_escape(r.error_msg)
        << "\",\"ed25519_verified\":" << (r.ed25519_verified ? "true" : "false")
        << ",\"policy_sha3_512\":\"" << json_escape(r.policy_sha) << "\",\"state_a_ref\":\""
        << json_escape(r.state_a_ref) << "\",\"state_c_ref\":"
        << (r.state_c_ref.empty() ? "null" : ("\"" + json_escape(r.state_c_ref) + "\""))
        << ",\"commit_receipt\":\"" << json_escape(r.commit_receipt)
        << "\",\"parent_receipt_ref\":\"" << json_escape(r.parent_receipt_ref)
        << "\",\"quarantine_canonfs_ref\":\"" << json_escape(r.quarantine_ref) << "\"}";
  }
  oss << "],\"quarantines\":[";
  size_t emitted_q = 0;
  for (size_t i = 0; i < quarantines.size(); ++i) {
    const std::string& qref = quarantines[i].ref_hex;
    const std::string& qraw = quarantines[i].raw_json;
    const auto& qinfo = q_resolutions[qref];
    if (!filter.status.empty() && qinfo.state != filter.status) continue;
    if (filter.limit > 0 && static_cast<int>(emitted_q) >= filter.limit) break;
    if (emitted_q > 0) oss << ",";
    ++emitted_q;
    const std::string res_fields = "\"resolution_state\":\"" + json_escape(qinfo.state) +
                                   "\",\"resolution_receipt_ref\":\"" +
                                   json_escape(qinfo.receipt_ref) + "\"";
    if (!qraw.empty() && qraw.front() == '{') {
      oss << "{\"quarantine_canonfs_ref\":\"" << json_escape(qref) << "\"," << res_fields << ","
          << qraw.substr(1);
    } else {
      oss << "{\"quarantine_canonfs_ref\":\"" << json_escape(qref) << "\"," << res_fields << "}";
    }
  }
  oss << "]}";

  out.ok = all_ok;
  out.ledger_not_found = ledger_not_found;
  out.total_receipts = static_cast<int>(receipts.size());
  out.pending_quarantines = pending_q;
  out.tamper_errors = tamper_errors;
  out.json = oss.str();
  return out;
}
