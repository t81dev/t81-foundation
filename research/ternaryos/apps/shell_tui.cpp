// experimental/ternaryos/apps/shell_tui.cpp

#include "t81/axion/shell/shell_session.hpp"

#include "../shell/command_catalog.hpp"
#include "shell_batch.hpp"

#include <ftxui/component/component.hpp>
#include <ftxui/component/event.hpp>
#include <ftxui/component/screen_interactive.hpp>
#include <ftxui/dom/elements.hpp>
#include <ftxui/screen/color.hpp>
#include <ftxui/screen/screen.hpp>

#include <cstdio>
#include <cstdlib>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

using namespace ftxui;

namespace {

struct ShellTuiHandoff {
  bool        present{false};
  std::string source;
  std::string profile_summary;
  std::string storage_binding_name;
  std::string display_binding_name;
  std::string canonfs_mode_summary;
  std::string prompt;
  std::string command;
  std::string status_line;
  std::vector<std::string> transcript_lines;
};

std::vector<std::string> split_lines(const std::string& text);

const char* env_or_null(const char* name) {
  const char* value = std::getenv(name);
  return (value != nullptr && *value != '\0') ? value : nullptr;
}

ShellTuiHandoff shell_tui_handoff_from_env() {
  ShellTuiHandoff handoff;
  const char* source = env_or_null("T81_TUI_HANDOFF_SOURCE");
  if (source == nullptr) return handoff;

  handoff.present = true;
  handoff.source = source;
  if (const char* value = env_or_null("T81_TUI_HANDOFF_PROFILE")) {
    handoff.profile_summary = value;
  }
  if (const char* value = env_or_null("T81_TUI_HANDOFF_STORAGE")) {
    handoff.storage_binding_name = value;
  }
  if (const char* value = env_or_null("T81_TUI_HANDOFF_DISPLAY")) {
    handoff.display_binding_name = value;
  }
  if (const char* value = env_or_null("T81_TUI_HANDOFF_CANONFS")) {
    handoff.canonfs_mode_summary = value;
  }
  if (const char* value = env_or_null("T81_TUI_HANDOFF_PROMPT")) {
    handoff.prompt = value;
  }
  if (const char* value = env_or_null("T81_TUI_HANDOFF_COMMAND")) {
    handoff.command = value;
  }
  if (const char* value = env_or_null("T81_TUI_HANDOFF_STATUS")) {
    handoff.status_line = value;
  }
  if (const char* value = env_or_null("T81_TUI_HANDOFF_TRANSCRIPT")) {
    std::string current;
    for (char ch : std::string(value)) {
      if (ch == '\n') {
        handoff.transcript_lines.push_back(current);
        current.clear();
      } else {
        current.push_back(ch);
      }
    }
    if (!current.empty()) {
      handoff.transcript_lines.push_back(current);
    }
  }
  return handoff;
}

std::string shell_tui_status_value(const char* value, const std::string& override_value) {
  if (!override_value.empty()) return override_value;
  return value != nullptr ? value : "";
}

std::string shell_tui_canonfs_value(const t81::ternaryos::ShellCommandContext& context,
                                    const ShellTuiHandoff& handoff) {
  if (!handoff.canonfs_mode_summary.empty()) return handoff.canonfs_mode_summary;
  return context.canonfs_mode_summary != nullptr ? context.canonfs_mode_summary : "n/a";
}

std::string render_text_block(const char* text) {
  return text != nullptr ? std::string(text) : std::string();
}

std::string render_help_text() {
  std::ostringstream out;
  out << "builtins";
  t81::ternaryos::shell_emit_help(
      t81::ternaryos::ShellSurface::HostedPhase5,
      false,
      [&](const char* name, const char* summary) {
        out << '\n' << name << " -- " << summary;
      });
  return out.str();
}

std::string render_status_text(const t81::ternaryos::ShellCommandContext& context) {
  std::ostringstream out;
  t81::ternaryos::shell_emit_status_from_context(
      context,
      [&](const char* header) {
        if (header != nullptr && *header != '\0') out << header << '\n';
      },
      [&](const char* label, const char* value) { out << label << ' ' << value << '\n'; },
      [&](const char* label, unsigned long long value) { out << label << ' ' << value << '\n'; });
  std::string text = out.str();
  if (!text.empty() && text.back() == '\n') text.pop_back();
  return text;
}

std::string render_canonfs_text(const t81::ternaryos::ShellCommandContext& context) {
  std::ostringstream out;
  t81::ternaryos::shell_emit_canonfs_from_context(
      context,
      [&](const char* header) { out << header << '\n'; },
      [&](const char* label, const char* value) { out << "  " << label << ' ' << value << '\n'; });
  std::string text = out.str();
  if (!text.empty() && text.back() == '\n') text.pop_back();
  return text;
}

class HandoffShellBackend final : public t81::ternaryos::ShellBackend {
public:
  explicit HandoffShellBackend(const ShellTuiHandoff& handoff) {
    context_.surface = t81::ternaryos::ShellSurface::HostedPhase5;
    state_.profile_summary = handoff.profile_summary.empty()
                                 ? "qemu-armv8:AArch64/EDK2/slice6-boot-probe"
                                 : handoff.profile_summary;
    state_.storage_binding_name = handoff.storage_binding_name.empty()
                                      ? "in-memory handoff"
                                      : handoff.storage_binding_name;
    state_.display_binding_name = handoff.display_binding_name.empty()
                                      ? "serial-console handoff"
                                      : handoff.display_binding_name;
    state_.available_commands = {"help", "studio", "agent", "policy", "status", "canonfs"};
    state_.transcript_lines = handoff.transcript_lines;
    state_.transcript_text = [this] {
      std::string text;
      for (std::size_t i = 0; i < state_.transcript_lines.size(); ++i) {
        if (i != 0) text.push_back('\n');
        text += state_.transcript_lines[i];
      }
      return text;
    }();
    state_.framebuffer_ascii = "handoff pending hosted rendering";

    context_.profile_summary = state_.profile_summary.c_str();
    context_.storage_binding_name = state_.storage_binding_name.c_str();
    context_.display_binding_name = state_.display_binding_name.c_str();
    context_.canonfs_mode_summary = handoff.canonfs_mode_summary.empty()
                                        ? "in-memory"
                                        : handoff.canonfs_mode_summary.c_str();
    context_.durable_anchor_present = false;
    context_.command_count = 0;
    context_.durable_ref_count = 0;
    context_.recovered_entries = 0;
    context_.rendered_glyphs = 0;
    context_.has_hosted_session_status = true;
    context_.has_canonfs_status = true;
  }

  const t81::ternaryos::ShellSessionState& state() const override { return state_; }

  t81::ternaryos::ShellCommandContext command_context() const override { return context_; }

  bool execute_command(std::string_view command_view) override {
    const std::string command(command_view);
    if (command.empty()) return true;

    std::string result;
    if (const auto builtin = t81::ternaryos::shell_builtin_command(command.c_str());
        builtin != t81::ternaryos::ShellBuiltinCommand::None) {
      const auto view = t81::ternaryos::shell_builtin_view(
          builtin, t81::ternaryos::ShellSurface::HostedPhase5);
      switch (view.kind) {
        case t81::ternaryos::ShellBuiltinViewKind::HelpCatalog:
          result = render_help_text();
          break;
        case t81::ternaryos::ShellBuiltinViewKind::TextBlock:
          result = render_text_block(view.text);
          break;
        case t81::ternaryos::ShellBuiltinViewKind::None:
          break;
      }
    } else if (command == "status") {
      result = render_status_text(context_);
    } else if (command == "canonfs") {
      result = render_canonfs_text(context_);
    } else {
      result = "handoff view: command unavailable";
    }

    state_.command_records.push_back({command, result});
    state_.session_command_count = state_.command_records.size();
    context_.command_count = static_cast<unsigned long long>(state_.session_command_count);
    state_.transcript_lines.push_back("tsh> " + command);
    for (const auto& line : split_lines(result)) {
      state_.transcript_lines.push_back(line);
    }
    state_.transcript_text.clear();
    for (std::size_t i = 0; i < state_.transcript_lines.size(); ++i) {
      if (i != 0) state_.transcript_text.push_back('\n');
      state_.transcript_text += state_.transcript_lines[i];
    }
    return true;
  }

private:
  t81::ternaryos::ShellSessionState state_{};
  t81::ternaryos::ShellCommandContext context_{};
};

bool shell_tui_show_hosted_bootstrap(const t81::ternaryos::ShellCommandContext& context,
                                     const ShellTuiHandoff& handoff) {
  return !(handoff.present && context.command_count == 0);
}

std::vector<std::string> split_lines(const std::string& text) {
  std::vector<std::string> out;
  std::string current;
  for (char ch : text) {
    if (ch == '\n') {
      out.push_back(current);
      current.clear();
    } else {
      current.push_back(ch);
    }
  }
  out.push_back(current);
  return out;
}

Element shell_tui_document(const t81::ternaryos::ShellSessionState& state,
                           const t81::ternaryos::ShellCommandContext& context,
                           const ShellTuiHandoff& handoff,
                           bool handoff_mode,
                           const std::string& command_buffer,
                           const std::string& status_line) {
  const bool show_hosted_bootstrap =
      handoff_mode ? shell_tui_show_hosted_bootstrap(context, handoff) : true;
  Elements transcript;
  if (handoff_mode) {
    transcript.push_back(text("HANDOFF FROM AXION SERIAL SHELL") | color(Color::Yellow) | bold);
    if (!handoff.transcript_lines.empty()) {
      for (const auto& line : handoff.transcript_lines) {
        const bool is_prompt = line.rfind("[axion@T81", 0) == 0;
        transcript.push_back(text(line) | color(is_prompt ? Color::Cyan : Color::White));
      }
    } else if (!handoff.prompt.empty()) {
      transcript.push_back(text(handoff.prompt + " " + handoff.command) | color(Color::Cyan));
    }
  }
  if (show_hosted_bootstrap) {
    for (const auto& line : state.transcript_lines) {
      const bool is_prompt = line.rfind("tsh>", 0) == 0;
      transcript.push_back(text(line) | color(is_prompt ? Color::Cyan : Color::White));
    }
  }

  Elements status = {
      text("Profile: " +
           shell_tui_status_value(context.profile_summary, handoff.profile_summary)) |
          color(Color::Green),
      text("Storage: " +
           shell_tui_status_value(context.storage_binding_name, handoff.storage_binding_name)),
      text("Display: " +
           shell_tui_status_value(context.display_binding_name, handoff.display_binding_name)),
      text("Session Commands: " + std::to_string(context.command_count)),
      text("Durable Refs: " + std::to_string(context.durable_ref_count)),
      text(std::string("Durable Anchor: ") +
           (context.durable_anchor_present ? "present" : "missing")) |
          color(context.durable_anchor_present ? Color::Green : Color::Yellow),
      text("Recovered: " + std::to_string(context.recovered_entries) + " block(s)"),
      text("Glyphs: " + std::to_string(context.rendered_glyphs)),
      text("CanonFS: " + shell_tui_canonfs_value(context, handoff)) |
          color(Color::Yellow),
  };
  if (handoff_mode) {
    status.push_back(text("Handoff: " + handoff.source) | color(Color::Cyan));
    status.push_back(text("Mode: handoff view (read-only)") | color(Color::Yellow));
  } else {
    status.push_back(text("Mode: hosted shell session") | color(Color::Green));
  }

  Elements commands;
  if (handoff_mode) {
    for (const auto& name : state.available_commands) {
      commands.push_back(text(name) | color(Color::Magenta));
    }
    commands.push_back(text("hosted") | color(Color::Yellow));
  } else {
    for (const auto& spec : t81::ternaryos::kShellCommandCatalog) {
      if (!t81::ternaryos::shell_command_visible(
              spec, t81::ternaryos::ShellSurface::HostedPhase5)) {
        continue;
      }
      if (!spec.main_help) continue;
      commands.push_back(text(spec.name) | color(Color::Magenta));
    }
    commands.push_back(text("help operator") | color(Color::Yellow));
  }

  Elements framebuffer;
  if (show_hosted_bootstrap) {
    for (const auto& line : split_lines(state.framebuffer_ascii)) {
      framebuffer.push_back(text(line) | color(Color::GrayLight));
    }
  } else {
    framebuffer.push_back(text("handoff pending hosted rendering") | color(Color::GrayDark));
  }

  auto header = hbox({
      text(" Axion Shell ") | bold | color(Color::Black) | bgcolor(Color::Cyan),
      text(handoff_mode ? "  handoff view  " : "  hosted session  ") | color(Color::White),
      filler(),
      text(handoff_mode ? " hosted to enter hosted mode  esc quit "
                        : " type command  enter run  backspace edit  esc quit ") |
          color(Color::GrayDark),
  });

  auto input_panel = window(
      text(" Command ") | bold | color(Color::Cyan),
      hbox({
          text("tsh> ") | color(Color::Cyan),
          text(command_buffer.empty() ? "<type a command>" : command_buffer) |
              color(command_buffer.empty() ? Color::GrayDark : Color::White),
      }));

  auto transcript_panel = window(
      text(" Transcript ") | bold | color(Color::Cyan),
      vbox(std::move(transcript)) | flex);

  auto status_panel = window(
      text(" Session ") | bold | color(Color::Green),
      vbox({
          vbox(std::move(status)) | flex,
          separator(),
          text(status_line) | color(Color::Yellow),
      }) | flex);

  auto commands_panel = window(
      text(" Builtins ") | bold | color(Color::Magenta),
      vbox(std::move(commands)) | flex);

  auto framebuffer_panel = window(
      text(" Framebuffer Preview ") | bold | color(Color::Yellow),
      vbox(std::move(framebuffer)) | flex);

  return vbox({
             header,
             separator(),
             hbox({
                 transcript_panel | flex,
                 vbox({
                     input_panel | size(HEIGHT, LESS_THAN, 3),
                     status_panel | flex,
                     commands_panel | size(HEIGHT, LESS_THAN, 9),
                 }) | size(WIDTH, GREATER_THAN, 34),
             }) | flex,
             framebuffer_panel | size(HEIGHT, LESS_THAN, 12),
         }) |
         border;
}

}  // namespace

int main(int argc, char** argv) {
  const auto handoff = shell_tui_handoff_from_env();
  t81::ternaryos::tool::BatchOptions batch;
  bool snapshot = false;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (t81::ternaryos::tool::is_help(arg)) {
      std::puts(
          "Usage: t81_ternaryos_shell_tui [options]\n\n"
          "Opens the hosted TernaryOS demo shell TUI. Escape quits.\n"
          "  --snapshot      render one frame to stdout\n"
          "  --exec CMD      run CMD without the TUI (repeatable)\n"
          "  --script FILE   run one command per line; - reads stdin\n"
          "  --json          print --exec/--script results as JSON\n"
          "  --keep-going    continue after a failed command");
      return 0;
    }
    if (arg == "--snapshot") {
      snapshot = true;
      continue;
    }
    bool handled = false;
    if (!t81::ternaryos::tool::parse_batch_flag(argc, argv, i, batch, handled)) return 2;
    if (!handled) {
      std::fprintf(stderr, "unknown option: %s\n", arg.c_str());
      return 2;
    }
  }
  if ((batch.json || batch.keep_going) && !batch.active) {
    std::fputs("--json and --keep-going require --exec or --script\n", stderr);
    return 2;
  }
  if (snapshot && batch.active) {
    std::fputs("--snapshot cannot be combined with --exec or --script\n", stderr);
    return 2;
  }
  if (snapshot) {
    t81::ternaryos::ShellSessionState snapshot_state{};
    t81::ternaryos::ShellCommandContext snapshot_context{};
    snapshot_context.surface = t81::ternaryos::ShellSurface::HostedPhase5;
    snapshot_context.has_hosted_session_status = true;
    snapshot_context.has_canonfs_status = true;

    if (handoff.present) {
      snapshot_context.profile_summary =
          handoff.profile_summary.empty() ? nullptr : handoff.profile_summary.c_str();
      snapshot_context.storage_binding_name =
          handoff.storage_binding_name.empty() ? nullptr : handoff.storage_binding_name.c_str();
      snapshot_context.display_binding_name =
          handoff.display_binding_name.empty() ? nullptr : handoff.display_binding_name.c_str();
      snapshot_context.canonfs_mode_summary =
          handoff.canonfs_mode_summary.empty() ? nullptr : handoff.canonfs_mode_summary.c_str();
    } else {
      auto scripted = t81::ternaryos::build_scripted_shell_session(true);
      if (!scripted.has_value()) {
        std::fputs("build_scripted_shell_session failed\n", stderr);
        return 1;
      }
      snapshot_state = *scripted;
      snapshot_context.profile_summary = snapshot_state.profile_summary.c_str();
      snapshot_context.storage_binding_name = snapshot_state.storage_binding_name.c_str();
      snapshot_context.display_binding_name = snapshot_state.display_binding_name.c_str();
      snapshot_context.durable_anchor_present = snapshot_state.durable_anchor_present;
      snapshot_context.command_count = snapshot_state.session_command_count;
      snapshot_context.durable_ref_count = snapshot_state.durable_ref_count;
      snapshot_context.recovered_entries = snapshot_state.recovered_entries;
      snapshot_context.rendered_glyphs = snapshot_state.rendered_glyphs;
      snapshot_context.canonfs_mode_summary = "persistent (CanonStore-backed)";
    }

    auto screen = Screen::Create(Dimension::Fixed(100), Dimension::Fixed(30));
    Render(screen, shell_tui_document(
                       snapshot_state,
                       snapshot_context,
                       handoff,
                       handoff.present,
                       handoff.present ? std::string() : "help",
                       handoff.present ? handoff.status_line : "snapshot replay"));
    std::printf("%s", screen.ToString().c_str());
    return 0;
  }

  std::optional<t81::ternaryos::ShellSession> session;
  std::unique_ptr<t81::ternaryos::ShellBackend> handoff_backend;
  t81::ternaryos::ShellBackend* backend = nullptr;
  bool handoff_mode = handoff.present;
  if (handoff_mode) {
    handoff_backend = std::make_unique<HandoffShellBackend>(handoff);
    backend = handoff_backend.get();
  } else {
    session = t81::ternaryos::ShellSession::create(true);
    if (!session.has_value()) {
      std::fputs("ShellSession::create failed\n", stderr);
      return 1;
    }
    backend = &*session;
  }

  if (batch.active) return t81::ternaryos::tool::run_batch(*backend, batch);

  std::string command_buffer = handoff.present ? std::string() : "help";
  int exit_code = 0;
  std::string status_line = handoff.present ? handoff.status_line : "ready";

  auto renderer = Renderer([&] {
    return shell_tui_document(
        backend->state(), backend->command_context(), handoff, handoff_mode, command_buffer, status_line);
  });
  auto screen = ScreenInteractive::Fullscreen();
  auto app = CatchEvent(renderer, [&](Event event) {
    if (event == Event::Escape) {
      screen.ExitLoopClosure()();
      return true;
    }
    if (event == Event::Backspace) {
      while (!command_buffer.empty()) {
        const auto c = static_cast<unsigned char>(command_buffer.back());
        command_buffer.pop_back();
        if ((c & 0xC0) != 0x80) break;
      }
      return true;
    }
    if (event == Event::Return) {
      const auto submitted = command_buffer;
      if (handoff_mode && submitted == "hosted") {
        session = t81::ternaryos::ShellSession::create(true);
        if (!session.has_value()) {
          status_line = "failed to enter hosted mode";
        } else {
          handoff_backend.reset();
          backend = &*session;
          handoff_mode = false;
          status_line = "entered hosted shell mode";
        }
        command_buffer.clear();
        return true;
      }
      if (backend->execute_command(submitted)) {
        status_line = submitted.empty() ? "executed: <empty>" : "executed: " + submitted;
      } else {
        status_line = submitted.empty() ? "execution failed: <empty>"
                                        : "execution failed: " + submitted;
      }
      command_buffer.clear();
      const auto& records = backend->state().command_records;
      if (!records.empty() && records.back().result.starts_with("session exit requested")) {
        const auto pos = records.back().result.find(" code ");
        if (pos != std::string::npos) exit_code = std::stoi(records.back().result.substr(pos + 6));
        screen.ExitLoopClosure()();
      }
      return true;
    }
    if (event.is_character()) {
      const auto chars = event.character();
      if (!chars.empty() && static_cast<unsigned char>(chars[0]) >= 32 && chars[0] != 127) {
        command_buffer += chars;
        return true;
      }
    }
    if (event == Event::ArrowUp) {
      command_buffer = "history";
      return true;
    }
    if (event == Event::ArrowDown) {
      command_buffer = "profile";
      return true;
    }
    return false;
  });

  screen.Loop(app);
  return exit_code;
}
