#include "cli/cli/core/mcp_internal/mcp_io_jail.hpp"

#include "cli/cli/core/mcp_internal/mcp_json.hpp"
#include "t81/crypto/sha3.hpp"

#include <algorithm>
#include <fstream>
#include <system_error>

namespace t81::cli::mcp_detail {

bool PathJail::within(const fs::path& canonical) const {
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

bool PathJail::resolve(const fs::path& input, fs::path& canonical) const {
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

bool PathJail::resolve(const std::string& input, fs::path& canonical) const {
  if (input.find('\0') != std::string::npos) {
    last_error = "could not resolve path";
    return false;
  }
  return resolve(fs::path(input), canonical);
}

bool PathJail::writable(const fs::path& canonical) const {
  if (read_only.empty()) return true;
  // Fold case so a differently cased spelling cannot reach a reserved path.
  auto fold = [](const fs::path& p) {
    std::string s = p.lexically_normal().generic_string();
    for (char& c : s) {
      if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    }
    return fs::path(s);
  };
  PathJail guarded;
  for (const auto& r : read_only) guarded.roots.push_back(fold(r));
  if (!guarded.within(fold(canonical))) return true;
  last_error = "path is reserved for TernaryOS policy or session state";
  return false;
}

std::string PathJail::relative_posix(const fs::path& canonical) const {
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

bool write_file_bytes_atomic(const PathJail& jail, const fs::path& path,
                             const std::vector<uint8_t>& data) {
  fs::path canonical;
  if (!jail.resolve(path, canonical) || !jail.writable(canonical)) return false;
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
  if (!jail.resolve(path, canonical) || !jail.writable(canonical)) return false;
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

}  // namespace t81::cli::mcp_detail
