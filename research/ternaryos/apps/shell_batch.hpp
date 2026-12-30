#pragma once

// Non-interactive driver for the hosted demo shell.

#include "t81/axion/shell/shell_session.hpp"
#include "tool_cli.hpp"

#include <cstdio>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

namespace t81::ternaryos::tool {

struct BatchOptions {
  std::vector<std::string> commands;
  bool active{false};
  bool json{false};
  bool keep_going{false};
};

// Consumes a batch flag at argv[i]. Returns false on a malformed flag.
inline bool parse_batch_flag(int argc, char** argv, int& i, BatchOptions& opts, bool& handled) {
  const std::string_view arg = argv[i];
  handled = true;
  if (arg == "--json") {
    opts.json = true;
    return true;
  }
  if (arg == "--keep-going") {
    opts.keep_going = true;
    return true;
  }
  if (arg == "--exec" || arg == "--script") {
    if (i + 1 >= argc) {
      std::fprintf(stderr, "%s requires a value\n", argv[i]);
      return false;
    }
    const std::string value = argv[++i];
    opts.active = true;
    if (arg == "--exec") {
      opts.commands.push_back(value);
      return true;
    }
    std::ifstream file;
    if (value != "-") {
      file.open(value);
      if (!file) {
        std::fprintf(stderr, "cannot read script: %s\n", value.c_str());
        return false;
      }
    }
    std::istream& in = value == "-" ? std::cin : file;
    std::string line;
    while (std::getline(in, line)) {
      if (!line.empty() && line.back() == '\r') line.pop_back();
      const auto start = line.find_first_not_of(" \t");
      if (start == std::string::npos || line[start] == '#') continue;
      opts.commands.push_back(line.substr(start));
    }
    return true;
  }
  handled = false;
  return true;
}

inline bool shell_result_failed(std::string_view result) {
  std::istringstream in{std::string(result.substr(0, result.find('\n')))};
  std::string word;
  in >> word;
  if (word == "unknown" || word == "parse") return true;
  if (result.starts_with("session exited") || result.starts_with("handoff view:")) return true;
  while (in >> word) {
    if (!word.empty() && word.back() == ':') word.pop_back();
    for (const char* bad : {"invalid", "missing", "failed", "unavailable", "unsupported",
                            "denied", "not-script", "too"}) {
      if (word == bad) return true;
    }
    if (word == "ok") return false;
  }
  return false;
}

inline int run_batch(ShellBackend& backend, const BatchOptions& opts) {
  std::vector<ShellCommandRecord> records;
  int exit_code = 0;
  for (const auto& command : opts.commands) {
    const auto before = backend.state().command_records.size();
    if (!backend.execute_command(command)) {
      std::fputs("shell backend failed\n", stderr);
      return 1;
    }
    const auto& all = backend.state().command_records;
    const std::size_t from = all.size() > before ? before : (all.empty() ? 0 : all.size() - 1);
    bool failed = false;
    bool exited = false;
    for (std::size_t k = from; k < all.size(); ++k) {
      records.push_back(all[k]);
      failed = failed || shell_result_failed(all[k].result);
      const std::string_view prefix = "session exit requested";
      if (all[k].result.starts_with(prefix)) {
        exited = true;
        const auto pos = all[k].result.find(" code ");
        if (pos != std::string::npos) exit_code = std::stoi(all[k].result.substr(pos + 6));
      }
    }
    if (failed && exit_code == 0) exit_code = 1;
    if (exited || (failed && !opts.keep_going)) break;
  }
  if (opts.json) {
    std::string out = "{\"schema\":\"t81.ternaryos-demo-shell.v1\",\"ok\":";
    out += exit_code == 0 ? "true" : "false";
    out += ",\"exit_code\":" + std::to_string(exit_code) + ",\"results\":[";
    for (std::size_t k = 0; k < records.size(); ++k) {
      if (k != 0) out += ',';
      out += "{\"command\":" + json_string(records[k].command) + ",\"ok\":" +
             (shell_result_failed(records[k].result) ? "false" : "true") +
             ",\"output\":" + json_string(records[k].result) + "}";
    }
    out += "]}";
    std::puts(out.c_str());
  } else {
    for (const auto& record : records) {
      std::printf("tsh> %s\n%s\n", record.command.c_str(), record.result.c_str());
    }
  }
  return exit_code;
}

}  // namespace t81::ternaryos::tool
