#pragma once

#include "cli/cli/core/mcp_internal/mcp_io_jail.hpp"
#include "t81/axion/policy.hpp"

#include <cstddef>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace t81::cli::mcp_detail {

bool policy_admits_hash(const t81::axion::Policy& policy, const std::string& hash);
size_t policy_allowed_hash_count(const t81::axion::Policy& policy);
int mode_rank(const std::string& m);
bool action_type_token(std::string_view text);
std::optional<std::string> match_reason_mode(std::string_view text,
                                             std::string_view reason_prefix);
std::string resolve_floor(const std::string& policy_text, const std::string& action_type);
bool policy_has_reason_literal(const std::string& policy_text, const std::string& literal);
int evaluate_advisory_trit(const std::string& policy_text, const std::string& advisory_id);
std::vector<std::string> extract_reason_values(std::string_view text, std::string_view prefix,
                                               bool allow_spaces = false);
std::vector<std::string> extract_required_prog_hashes(std::string_view text);

struct CryptoEpochResolution {
  bool ok = true;
  bool present = false;
  std::string mode;
  std::string invalid_value;
};

int crypto_epoch_rank(std::string_view mode);
CryptoEpochResolution resolve_crypto_epoch(const std::string& policy_text);
std::string stricter_crypto_epoch(std::string_view a, std::string_view b);

bool glob_match_segment(std::string_view pat, std::string_view seg);
std::vector<std::string_view> split_posix_segments(std::string_view s);
bool glob_match_path(std::string_view pattern, std::string_view rel_path);

enum class PathCapVerdict { None, Allow, Defer, Deny };

struct PathCapResult {
  PathCapVerdict verdict = PathCapVerdict::None;
  std::string matched_rule;
  std::string rel_path;
  bool has_allow_rules = false;
};

PathCapResult evaluate_path_capability(const std::string& policy_text, const PathJail& jail,
                                       const fs::path& target_canon);

struct CmdCapResult {
  PathCapVerdict verdict = PathCapVerdict::None;
  std::string matched_rule;
  bool has_allow_rules = false;
};

bool glob_match_cmd(std::string_view pat, std::string_view text);
CmdCapResult evaluate_command_capability(const std::string& policy_text, const std::string& cmd);
std::string build_decision_reason_json(const std::string& code, const std::string& matched_rule,
                                       const std::string& rel_path, int trit);

}  // namespace t81::cli::mcp_detail
