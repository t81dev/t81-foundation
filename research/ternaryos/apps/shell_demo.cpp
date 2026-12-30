// research/ternaryos/apps/shell_demo.cpp

#include "shell_batch.hpp"
#include "t81/axion/shell/shell_session.hpp"

#include <cstdio>
#include <string>

int main(int argc, char** argv) {
  namespace tool = t81::ternaryos::tool;
  tool::BatchOptions batch;
  bool quiet = false;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (tool::is_help(arg)) {
      std::puts(
          "Usage: t81_ternaryos_shell_demo [options]\n\n"
          "Runs the hosted TernaryOS demo shell. With no options it replays a fixed script.\n"
          "  --exec CMD      run CMD (repeatable)\n"
          "  --script FILE   run one command per line; - reads stdin\n"
          "  --json          print results as JSON\n"
          "  --keep-going    continue after a failed command\n"
          "  --quiet         hide boot output");
      return 0;
    }
    if (arg == "--quiet") {
      quiet = true;
      continue;
    }
    bool handled = false;
    if (!tool::parse_batch_flag(argc, argv, i, batch, handled)) return 2;
    if (!handled) {
      std::fprintf(stderr, "unknown option: %s\n", arg.c_str());
      return 2;
    }
  }

  if (batch.active || batch.json) {
    if (!batch.active) batch.commands = t81::ternaryos::default_shell_command_sequence();
    auto session = t81::ternaryos::ShellSession::create(true);
    if (!session.has_value()) {
      std::fputs("ShellSession::create failed\n", stderr);
      return 1;
    }
    return tool::run_batch(*session, batch);
  }

  std::puts("=== Axion v0.1.0-alpha Phase 5 Shell Demo ===");

  const auto state = t81::ternaryos::build_scripted_shell_session(quiet);
  if (!state.has_value()) {
    std::fputs("build_scripted_shell_session failed\n", stderr);
    return 1;
  }

  std::printf("Shell: stored transcript through %s\n",
              state->storage_binding_name.c_str());
  std::printf("Shell: recovered %zu entry(ies), rendered %zu glyphs through %s\n",
              state->recovered_entries,
              state->rendered_glyphs,
              state->display_binding_name.c_str());
  std::puts("Shell framebuffer:");
  std::puts(state->framebuffer_ascii.c_str());
  return 0;
}
