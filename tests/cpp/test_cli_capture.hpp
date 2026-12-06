#pragma once

#include <chrono>
#include <filesystem>
#include <optional>
#include <string>
#include <vector>

#include "test_runtime_check.hpp"
#include "tools/cli/core/process_capture.hpp"

namespace t81::test_cli {

struct CommandResult {
  std::string stdout_text;
  std::string stderr_text;
  int exit_code = 0;
};

inline std::string strip_cr(std::string s) {
  std::string out;
  out.reserve(s.size());
  for (size_t i = 0; i < s.size(); ++i) {
    if (s[i] == '\r' && i + 1 < s.size() && s[i + 1] == '\n') continue;
    out.push_back(s[i]);
  }
  return out;
}

inline std::filesystem::path exe_path(const std::filesystem::path& dir, std::string_view name) {
#ifdef _WIN32
  std::string full(name);
  if (full.size() < 4 || full.substr(full.size() - 4) != ".exe") full += ".exe";
  return dir / full;
#else
  return dir / std::string(name);
#endif
}

inline CommandResult run_cli_in_dir(
    const std::filesystem::path& bin_path, const std::vector<std::string>& args,
    const std::optional<std::filesystem::path>& workdir = std::nullopt,
    std::chrono::seconds /*timeout*/ = std::chrono::seconds(20)) {
  std::vector<std::string> argv;
  argv.reserve(args.size() + 1);
  argv.push_back(std::filesystem::absolute(bin_path).string());
  argv.insert(argv.end(), args.begin(), args.end());

  const auto captured = t81::cli::run_process_capture(argv, workdir);
  T81_TEST_CHECK(captured.error_message.empty());

  CommandResult result;
  result.stdout_text = strip_cr(captured.stdout_text);
  result.stderr_text = strip_cr(captured.stderr_text);
  result.exit_code = captured.exit_code;
  return result;
}

inline CommandResult run_cli(const std::filesystem::path& bin_path,
                             const std::vector<std::string>& args,
                             std::chrono::seconds timeout = std::chrono::seconds(20)) {
  return run_cli_in_dir(bin_path, args, std::nullopt, timeout);
}

}  // namespace t81::test_cli
