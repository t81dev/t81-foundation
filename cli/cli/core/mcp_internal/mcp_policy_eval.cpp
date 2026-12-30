#include "cli/cli/core/mcp_internal/mcp_policy_eval.hpp"

#include "cli/cli/core/mcp_internal/mcp_json.hpp"

#include <cctype>
#include <cstdint>

namespace t81::cli::mcp_detail {

namespace {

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

}  // namespace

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

std::vector<std::string> extract_reason_values(std::string_view text, std::string_view prefix,
                                               bool allow_spaces) {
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

int crypto_epoch_rank(std::string_view mode) {
  if (mode == "permissive-classical") return 0;
  if (mode == "quarantine-classical") return 1;
  if (mode == "require-hybrid-pqc") return 2;
  if (mode == "require-hash-based-pqc") return 3;
  return -1;
}

CryptoEpochResolution resolve_crypto_epoch(const std::string& policy_text) {
  CryptoEpochResolution out;
  const auto values = extract_reason_values(policy_text, "crypto-epoch:");
  if (values.empty()) return out;
  out.present = true;
  int best_rank = -1;
  for (const auto& val : values) {
    const int rank = crypto_epoch_rank(val);
    if (rank < 0) {
      out.ok = false;
      out.invalid_value = val;
      out.mode.clear();
      return out;
    }
    if (rank > best_rank) {
      best_rank = rank;
      out.mode = val;
    }
  }
  return out;
}

std::string stricter_crypto_epoch(std::string_view a, std::string_view b) {
  const int ra = crypto_epoch_rank(a);
  const int rb = crypto_epoch_rank(b);
  if (ra < 0 && rb < 0) return "require-hash-based-pqc";
  if (ra < 0) return std::string(b);
  if (rb < 0) return std::string(a);
  return (ra >= rb) ? std::string(a) : std::string(b);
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

namespace {

bool has_shell_substitution_hazard(std::string_view cmd) {
  bool in_single = false;
  bool in_double = false;
  bool escaped = false;
  for (size_t i = 0; i < cmd.size(); ++i) {
    const char c = cmd[i];
    if (c == '\n' || c == '\r') return true;
    if (escaped) {
      escaped = false;
      continue;
    }
    if (in_single) {
      if (c == '\'') in_single = false;
      continue;
    }
    if (c == '\\') {
      escaped = true;
      continue;
    }
    if (c == '"') {
      in_double = !in_double;
      continue;
    }
    if (!in_double && c == '\'') {
      in_single = true;
      continue;
    }
    // Backticks and $(...) expand both unquoted and inside double quotes in POSIX shells.
    if (c == '`') return true;
    if (c == '$' && i + 1 < cmd.size() && cmd[i + 1] == '(') return true;
    // Process substitution <(...) and >(...) outside quotes.
    if (!in_double && (c == '<' || c == '>') && i + 1 < cmd.size() && cmd[i + 1] == '(') {
      return true;
    }
  }
  return false;
}

std::string_view trim_sv(std::string_view sv) {
  while (!sv.empty() && std::isspace(static_cast<unsigned char>(sv.front()))) sv.remove_prefix(1);
  while (!sv.empty() && std::isspace(static_cast<unsigned char>(sv.back()))) sv.remove_suffix(1);
  return sv;
}

std::vector<std::string_view> split_shell_subcommands(std::string_view cmd) {
  std::vector<std::string_view> parts;
  bool in_single = false;
  bool in_double = false;
  bool escaped = false;
  size_t seg_start = 0;
  for (size_t i = 0; i < cmd.size(); ++i) {
    const char c = cmd[i];
    if (escaped) {
      escaped = false;
      continue;
    }
    if (in_single) {
      if (c == '\'') in_single = false;
      continue;
    }
    if (c == '\\') {
      escaped = true;
      continue;
    }
    if (c == '"') {
      in_double = !in_double;
      continue;
    }
    if (!in_double && c == '\'') {
      in_single = true;
      continue;
    }
    if (!in_double) {
      if (c == ';' || c == '|' || c == '&') {
        const std::string_view seg = trim_sv(cmd.substr(seg_start, i - seg_start));
        if (!seg.empty()) parts.push_back(seg);
        if ((c == '|' || c == '&') && i + 1 < cmd.size() && cmd[i + 1] == c) {
          ++i;
        }
        seg_start = i + 1;
      }
    }
  }
  const std::string_view tail = trim_sv(cmd.substr(seg_start));
  if (!tail.empty()) parts.push_back(tail);
  return parts;
}

}  // namespace

CmdCapResult evaluate_command_capability(const std::string& policy_text, const std::string& cmd) {
  CmdCapResult out;
  const auto deny_pats = extract_reason_values(policy_text, "deny-cmd:", true);
  const auto defer_pats = extract_reason_values(policy_text, "defer-cmd:", true);
  const auto allow_pats = extract_reason_values(policy_text, "allow-cmd:", true);
  out.has_allow_rules = !allow_pats.empty();

  // 1. Explicit full-command deny always wins.
  for (const auto& pat : deny_pats) {
    if (glob_match_cmd(pat, cmd)) {
      out.verdict = PathCapVerdict::Deny;
      out.matched_rule = "deny-cmd:" + pat;
      return out;
    }
  }

  // 2. Reject unquoted/double-quoted shell command substitution or newlines fail-closed.
  if (has_shell_substitution_hazard(cmd)) {
    out.verdict = PathCapVerdict::Deny;
    out.matched_rule = "shell-meta:command-substitution";
    return out;
  }

  // 3. Evaluate each shell-chained subcommand independently under the worst-verdict lattice:
  //    Deny > Unmatched (when allow-cmd rules exist) > Defer > Allow.
  const auto subcmds = split_shell_subcommands(cmd);
  if (subcmds.empty()) return out;

  bool any_defer = false;
  std::string first_defer_rule;
  bool any_unmatched = false;
  bool all_allowed = true;
  std::string first_allow_rule;

  for (const std::string_view sub : subcmds) {
    bool matched_sub = false;
    for (const auto& pat : deny_pats) {
      if (glob_match_cmd(pat, sub)) {
        out.verdict = PathCapVerdict::Deny;
        out.matched_rule = "deny-cmd:" + pat;
        return out;
      }
    }
    for (const auto& pat : defer_pats) {
      if (glob_match_cmd(pat, sub)) {
        if (!any_defer) {
          any_defer = true;
          first_defer_rule = "defer-cmd:" + pat;
        }
        all_allowed = false;
        matched_sub = true;
        break;
      }
    }
    if (matched_sub) continue;
    for (const auto& pat : allow_pats) {
      if (glob_match_cmd(pat, sub)) {
        if (first_allow_rule.empty()) first_allow_rule = "allow-cmd:" + pat;
        matched_sub = true;
        break;
      }
    }
    if (!matched_sub) {
      any_unmatched = true;
      all_allowed = false;
    }
  }

  // Also honor full-command defer-cmd rules if no subcommand triggered deny/unmatched.
  if (!any_defer) {
    for (const auto& pat : defer_pats) {
      if (glob_match_cmd(pat, cmd)) {
        any_defer = true;
        first_defer_rule = "defer-cmd:" + pat;
        all_allowed = false;
        break;
      }
    }
  }

  if (any_unmatched && out.has_allow_rules) {
    out.verdict = PathCapVerdict::None;
    return out;
  }
  if (any_defer) {
    out.verdict = PathCapVerdict::Defer;
    out.matched_rule = first_defer_rule;
    return out;
  }
  if (all_allowed && !first_allow_rule.empty()) {
    out.verdict = PathCapVerdict::Allow;
    out.matched_rule = first_allow_rule;
    return out;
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
  // deny-path rules outrank allow-path rules, so an added allow-path clause cannot help.
  if (matched_rule.rfind("deny-path:", 0) == 0) {
    return "{\"fired_constraint\":\"" + json_escape_mcp(constraint) +
           "\",\"flippable\":true,\"minimal_delta\":{\"kind\":\"policy_or_input_change\","
           "\"code\":\"" +
           json_escape_mcp(code) +
           "\",\"message\":\"explicit deny-path rule; choose another path or ask the policy "
           "owner to change the rule\"}}";
  }
  if (!rel_path.empty() &&
      (trit == 0 || matched_rule.rfind("defer-path:", 0) == 0 || code == "ERR_POLICY_PATH_DENIED" ||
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

}  // namespace t81::cli::mcp_detail
