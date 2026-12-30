#pragma once

// Small command-line helpers shared by the TernaryOS demo and snapshot tools.

#include <chrono>
#include <cstdio>
#include <filesystem>
#include <functional>
#include <optional>
#include <random>
#include <string>
#include <string_view>
#include <system_error>

#if defined(_WIN32)
#include <io.h>
#else
#include <unistd.h>
#endif

namespace t81::ternaryos::tool {

inline std::string json_string(std::string_view text) {
  std::string out = "\"";
  for (const char ch : text) {
    const auto c = static_cast<unsigned char>(ch);
    switch (c) {
      case '"': out += "\\\""; break;
      case '\\': out += "\\\\"; break;
      case '\n': out += "\\n"; break;
      case '\r': out += "\\r"; break;
      case '\t': out += "\\t"; break;
      default:
        if (c < 0x20) {
          char buf[8];
          std::snprintf(buf, sizeof(buf), "\\u%04x", c);
          out += buf;
        } else {
          out.push_back(ch);
        }
    }
  }
  out.push_back('"');
  return out;
}

inline std::string temp_path(std::string_view stem) {
  std::error_code ec;
  auto dir = std::filesystem::temp_directory_path(ec);
  if (ec) dir = ".";
  std::random_device rd;
  const auto ticks = std::chrono::steady_clock::now().time_since_epoch().count();
  return (dir / (std::string(stem) + "_" + std::to_string(ticks) + "_" + std::to_string(rd()) +
                 ".blk"))
      .string();
}

// Redirects stdout to the null device while in scope.
class QuietStdout {
public:
  explicit QuietStdout(bool enabled = true) {
    if (!enabled) return;
    std::fflush(stdout);
#if defined(_WIN32)
    FILE* null_file = std::fopen("NUL", "w");
    if (null_file == nullptr) return;
    saved_ = _dup(_fileno(stdout));
    if (saved_ >= 0) _dup2(_fileno(null_file), _fileno(stdout));
#else
    FILE* null_file = std::fopen("/dev/null", "w");
    if (null_file == nullptr) return;
    saved_ = dup(fileno(stdout));
    if (saved_ >= 0) dup2(fileno(null_file), fileno(stdout));
#endif
    std::fclose(null_file);
  }
  QuietStdout(const QuietStdout&) = delete;
  QuietStdout& operator=(const QuietStdout&) = delete;
  ~QuietStdout() { restore(); }

  void restore() {
    if (saved_ < 0) return;
    std::fflush(stdout);
#if defined(_WIN32)
    _dup2(saved_, _fileno(stdout));
    _close(saved_);
#else
    dup2(saved_, fileno(stdout));
    close(saved_);
#endif
    saved_ = -1;
  }

private:
  int saved_{-1};
};

inline bool is_help(std::string_view arg) { return arg == "--help" || arg == "-h"; }

// Handles --help, --print and --json for snapshot tools. Returns an exit code
// when the invocation was handled, or nullopt for the positional form.
inline std::optional<int> snapshot_flags(int argc, char** argv, const char* name,
                                         const char* positional,
                                         const std::function<std::optional<std::string>()>& build) {
  if (argc < 2) return std::nullopt;
  const std::string_view arg = argv[1];
  if (is_help(arg)) {
    std::printf(
        "Usage: %s %s\n"
        "       %s --print | --json\n\n"
        "Writes a startup snapshot report and its C header.\n"
        "  --print   print the report to stdout\n"
        "  --json    print the report as JSON\n",
        name, positional, name);
    return 0;
  }
  if (arg != "--print" && arg != "--json") return std::nullopt;
  if (argc != 2) {
    std::fprintf(stderr, "%s: %s takes no other arguments\n", name, argv[1]);
    return 2;
  }
  QuietStdout quiet;
  const auto report = build();
  quiet.restore();
  if (!report.has_value()) {
    std::fprintf(stderr, "%s: failed to build report\n", name);
    return 1;
  }
  if (arg == "--print") {
    std::fputs(report->c_str(), stdout);
  } else {
    std::printf("{\"schema\":\"t81.ternaryos-snapshot.v1\",\"tool\":%s,\"report\":%s}\n",
                json_string(name).c_str(), json_string(*report).c_str());
  }
  return 0;
}

}  // namespace t81::ternaryos::tool
