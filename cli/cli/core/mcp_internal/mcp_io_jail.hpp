#pragma once

#include <cstdint>
#include <filesystem>
#include <string>
#include <string_view>
#include <vector>

namespace t81::cli::mcp_detail {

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

struct PathJail {
  std::vector<fs::path> roots;
  std::vector<fs::path> read_only;  // paths and directories that writes refuse
  mutable std::string last_error;
  static constexpr std::uintmax_t kMaxReadBytes = 64ull * 1024ull * 1024ull;

  bool within(const fs::path& canonical) const;
  bool writable(const fs::path& canonical) const;

  // Relative paths resolve under the first root. Absolute paths must land inside any root
  // after symlink and ".." canonicalization.
  bool resolve(const fs::path& input, fs::path& canonical) const;
  bool resolve(const std::string& input, fs::path& canonical) const;
  std::string relative_posix(const fs::path& canonical) const;
};

bool write_file_bytes_atomic(const PathJail& jail, const fs::path& path,
                             const std::vector<uint8_t>& data);
std::string sha3_512_hex(const std::vector<uint8_t>& bytes);
bool read_file_bytes(const PathJail& jail, const fs::path& path, std::vector<uint8_t>& out);
bool write_file_bytes(const PathJail& jail, const fs::path& path,
                      const std::vector<uint8_t>& data);
bool path_text_has_nul(const std::string& path);
bool read_file_bytes(const PathJail& jail, const std::string& path, std::vector<uint8_t>& out);
bool write_file_bytes_atomic(const PathJail& jail, const std::string& path,
                             const std::vector<uint8_t>& data);
std::string io_failure_json(const PathJail& jail, std::string_view fallback);
std::string read_git_head_sha(const PathJail& jail, const fs::path& repo_root,
                              std::string& ref_out);

}  // namespace t81::cli::mcp_detail
