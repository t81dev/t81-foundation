#include "cli/cli/core/cmd_ternaryos.hpp"

#include "cli/cli/core/help_text.hpp"
#include "cli/cli/core/ternaryos_core.hpp"

#include <algorithm>
#include <cctype>
#include <iostream>
#include <map>
#include <set>
#include <sstream>

using namespace t81::cli::ternos;
namespace subset = t81::ternaryos::subset;

namespace {

struct Options {
  std::map<std::string, std::vector<std::string>> values;
  std::set<std::string> flags;
  std::vector<std::string> positional;

  bool has(const std::string& k) const { return flags.count(k) != 0 || values.count(k) != 0; }
  std::string get(const std::string& k, const std::string& d = {}) const {
    const auto it = values.find(k);
    return it == values.end() ? d : it->second.back();
  }
  std::vector<std::string> all(const std::string& k) const {
    const auto it = values.find(k);
    return it == values.end() ? std::vector<std::string>{} : it->second;
  }
};

bool parse_options(const Args& args, const std::set<std::string>& valued,
                   const std::set<std::string>& flags, Options& o, Failure& err) {
  for (std::size_t i = 1; i < args.command_args.size(); ++i) {
    const std::string& a = args.command_args[i];
    if (flags.count(a)) {
      o.flags.insert(a);
    } else if (valued.count(a)) {
      if (i + 1 >= args.command_args.size()) {
        err = {"ERR_USAGE", a + " requires a value", ""};
        return false;
      }
      o.values[a].push_back(args.command_args[++i]);
    } else if (a.starts_with("-") && a != "-") {
      err = {"ERR_USAGE", "unknown option " + a, ""};
      return false;
    } else {
      o.positional.push_back(a);
    }
  }
  if (args.policy) o.values["--policy"] = {args.policy->string()};
  if (args.output) o.values["--out"] = {args.output->string()};
  if (args.trace || args.weights_model) {
    err = {"ERR_USAGE", "--trace and --weights-model are not supported here", ""};
    return false;
  }
  return true;
}

struct Emitter {
  std::string schema;
  bool json;

  int fail(const Failure& f, int rc = 1) const {
    if (json) {
      std::cout << failure_json(schema, f) << "\n";
    } else {
      std::cerr << "error: " << f.code << ": " << f.message << "\n";
    }
    return rc;
  }
  int emit(const std::string& j, const std::string& text, int rc = 0) const {
    if (json) {
      std::cout << j << "\n";
    } else {
      std::cout << text;
      if (text.empty() || text.back() != '\n') std::cout << "\n";
    }
    return rc;
  }
};

bool wants_json(const Args& args) {
  return std::find(args.command_args.begin(), args.command_args.end(), "--json") !=
         args.command_args.end();
}

bool read_policy(const std::string& path, std::string& text, Failure& err) {
  Bytes b;
  if (!read_any(path, b, 1u << 20)) {
    err = {"ERR_POLICY_IO", "could not read policy file " + path, ""};
    return false;
  }
  text = to_text(b);
  return true;
}

bool governance_from(const Options& o, Governance& gov, Failure& err) {
  std::string text = default_policy_text();
  if (o.has("--policy") && !read_policy(o.get("--policy"), text, err)) return false;
  if (o.has("--session")) {
    // A session's programs stay under that session's policy.
    std::string stored;
    if (!session_policy(o.get("--session"), stored, err)) return false;
    if (o.has("--policy") && text != stored) {
      err = {"ERR_SESSION_POLICY", "session is bound to a different policy", ""};
      return false;
    }
    text = std::move(stored);
  }
  return load_governance(text, gov, err);
}

bool make_jail(const std::string& root, PathJail& jail, Failure& err) {
  std::error_code ec;
  const fs::path canon = fs::canonical(root.empty() ? fs::current_path(ec) : fs::path(root), ec);
  if (ec || !fs::is_directory(canon, ec)) {
    err = {"ERR_USAGE", "workspace root is not a directory: " + root, ""};
    return false;
  }
  jail.roots.push_back(canon);
  return true;
}

bool read_commands(const Options& o, std::vector<std::string>& cmds, Failure& err) {
  cmds = o.all("--exec");
  if (o.has("--script")) {
    const std::string path = o.get("--script");
    std::string text;
    if (path == "-") {
      std::string line;
      while (std::getline(std::cin, line)) {
        text += line + "\n";
        if (text.size() > (4u << 20)) {
          err = {"ERR_USAGE", "script is too large", ""};
          return false;
        }
      }
    } else {
      Bytes b;
      if (!read_any(path, b, 4u << 20)) {
        err = {"ERR_IO", "could not read script " + path, ""};
        return false;
      }
      text = to_text(b);
    }
    for (auto& line : split_lines(text)) {
      const std::string t = trim(line);
      if (!t.empty() && !t.starts_with("#")) cmds.push_back(t);
    }
  }
  if (cmds.empty()) {
    err = {"ERR_USAGE", "provide --exec <command> or --script <file|->", ""};
    return false;
  }
  return true;
}

bool guest_config(const Options& o, const fs::path& build_dir, GuestConfig& cfg, Failure& err) {
  cfg.efi = o.has("--efi") ? fs::path(o.get("--efi")) : default_efi_path(build_dir);
  cfg.qemu = o.get("--qemu");
  cfg.firmware = o.get("--firmware");
  cfg.firmware_vars = o.get("--firmware-vars");
  if (o.has("--timeout")) {
    std::uint64_t t = 0;
    if (!parse_u64(o.get("--timeout"), t) || t < 1 || t > 3600) {
      err = {"ERR_USAGE", "--timeout must be 1-3600 seconds", ""};
      return false;
    }
    cfg.timeout_s = static_cast<int>(t);
  }
  return true;
}

bool load_payload(const std::string& ref, const fs::path& canon_root, const Governance& gov,
                  Payload& out, Failure& err) {
  Bytes b;
  if (ref.starts_with("sha3-256:")) {
    if (!read_canon_ref(canon_root, ref, b, err)) return false;
    return load_payload_bytes(b, "payload", out, err);
  }
  std::error_code ec;
  const fs::path cwd = fs::canonical(fs::current_path(ec), ec);
  const fs::path abs = fs::weakly_canonical(fs::absolute(ref, ec), ec);
  PathJail jail;
  jail.roots.push_back(cwd);
  const std::string rel = jail.within(abs) ? jail.relative_posix(abs) : abs.generic_string();
  const Verdict v = gov.path(rel);
  if (v.trit != 1) {
    err = {v.trit == 0 ? "ERR_POLICY_DEFERRED" : "ERR_POLICY_DENIED",
           "payload path " + rel + " is not allowed by policy", v.rule};
    return false;
  }
  if (!read_any(abs, b, 16u << 20)) {
    err = {"ERR_PAYLOAD_NOT_FOUND", "could not read payload " + ref, ""};
    return false;
  }
  return load_payload_bytes(b, abs.filename().string(), out, err);
}

bool gate_command(const Governance& gov, const std::string& cmd, Failure& err) {
  const Verdict v = gov.command(cmd);
  if (v.trit == 1) return true;
  err = {v.trit == 0 ? "ERR_POLICY_DEFERRED" : "ERR_POLICY_DENIED",
         "command '" + cmd + "' is not allowed by policy", v.rule};
  return false;
}

// Collapses spacing and gates the equivalent forms of a guest command.
bool gate_guest_command(const Governance& gov, std::string& cmd, Failure& err) {
  std::istringstream in(cmd);
  std::vector<std::string> words;
  for (std::string w; in >> w;) words.push_back(w);
  std::string norm;
  for (const auto& w : words) norm += (norm.empty() ? "" : " ") + w;
  cmd = norm;
  if (gov.denies("read")) {
    err = {"ERR_CAPABILITY", "policy denies the read capability", "ternaryos-deny:read"};
    return false;
  }
  if (!gate_command(gov, cmd, err)) return false;
  std::string head = words.front();
  std::string arg = words.size() > 1 ? words[1] : "";
  if (head == "canonfs" && words.size() >= 3 && (arg == "run" || arg == "hash")) {
    head = arg;
    arg = words[2];
  }
  if ((head == "run" || head == "hash" || head == "cat") && !arg.empty()) {
    const std::string bare = arg.starts_with("@") ? arg.substr(1) : arg;
    for (const std::string& form :
         {head + " " + bare, head + " @" + bare, "canonfs " + head + " " + bare}) {
      if (form == cmd) continue;
      const Verdict v = gov.command(form);
      // An allow rule for one spelling does not have to name the others.
      if (v.trit != 1 && v.rule != "no-matching-allow-cmd") {
        err = {v.trit == 0 ? "ERR_POLICY_DEFERRED" : "ERR_POLICY_DENIED",
               "command '" + cmd + "' is not allowed by policy", v.rule};
        return false;
      }
    }
  }
  if (head == "run" && gov.denies("run")) {
    err = {"ERR_CAPABILITY", "policy denies the run capability", "ternaryos-deny:run"};
    return false;
  }
  if (head == "compile") {
    err = {"ERR_USAGE", "the guest has no compiler; compile programs in a host session", ""};
    return false;
  }
  return true;
}

std::vector<std::string> words_of(const std::string& cmd) {
  std::istringstream in(cmd);
  std::vector<std::string> words;
  for (std::string w; in >> w;) words.push_back(w);
  return words;
}

// Returns the program a guest run command names, or an empty string.
std::string guest_run_target(const std::string& cmd) {
  const auto w = words_of(cmd);
  std::string t;
  if (w.size() >= 2 && w[0] == "run") t = w[1];
  if (w.size() >= 3 && w[0] == "canonfs" && w[1] == "run") t = w[2];
  if (t.starts_with("@")) t.erase(0, 1);
  return t;
}

using Inputs = std::map<std::string, std::vector<std::string>>;

std::string guest_name(const std::string& path) {
  std::string stem = fs::path(path).stem().string();
  for (char& ch : stem) {
    if (!valid_name(std::string(1, ch)) && ch != '.' && ch != '-') ch = '_';
  }
  if (stem.size() >= subset::kNameBytes) stem.resize(subset::kNameBytes - 1);
  return valid_name(stem) ? stem : "program";
}

bool guest_programs(const Options& o, const Governance& gov, const fs::path& canon_root,
                    std::vector<GuestProgram>& out, Failure& err, const Inputs& inputs = {}) {
  const auto specs = o.all("--program");
  if (specs.size() > subset::kMaxPrograms) {
    err = {"ERR_USAGE", "at most 4 --program entries", ""};
    return false;
  }
  for (const auto& spec : specs) {
    std::string name, path = spec;
    const auto eq = spec.find('=');
    if (eq != std::string::npos && valid_name(spec.substr(0, eq))) {
      name = spec.substr(0, eq);
      path = spec.substr(eq + 1);
    } else {
      name = guest_name(spec);
    }
    for (const auto& p : out) {
      if (p.name == name) {
        err = {"ERR_GUEST_NAME", "duplicate guest program name " + name, ""};
        return false;
      }
    }
    Payload p;
    Execution x;
    GuestProgram g;
    if (o.has("--session")) {
      if (!session_program(o.get("--session"), path, p, err)) return false;
    } else if (!load_payload(path, canon_root, gov, p, err)) {
      return false;
    }
    const auto in = inputs.find(name);
    if (!bind_inputs(p, in == inputs.end() ? std::vector<std::string>{} : in->second, err) ||
        !execute_host(p, gov, gov.max_steps, x, err) ||
        !prepare_guest_program(p, gov, x, name, g, err)) {
      return false;
    }
    out.push_back(std::move(g));
  }
  return true;
}

std::string program_json(const GuestProgram& g) {
  Obj o;
  o.str("name", g.name)
      .str("program_sha3_512", "sha3-512:" + g.digest)
      .num("instructions", static_cast<std::int64_t>(g.code.size()))
      .raw("expected", g.expected.json());
  if (!g.inputs.empty()) o.raw("inputs", g.inputs);
  return o.done();
}

bool base_store(const Options& o, Bytes& base, Failure& err) {
  if (!o.has("--base-store")) return true;
  if (!read_any(o.get("--base-store"), base) || base.size() < 512 ||
      to_text(Bytes(base.begin(), base.begin() + 4)) != "CST1") {
    err = {"ERR_STORE", "--base-store must be a CST1 store image", ""};
    return false;
  }
  for (std::size_t lba = 2; lba < subset::kDirLba && (lba + 1) * 512 <= base.size(); ++lba) {
    const std::uint8_t* sec = base.data() + lba * 512;
    if (sec[0] == 'T' && sec[1] == '8' && sec[2] == '1' && (sec[3] == 'X' || sec[3] == 'M')) {
      err = {"ERR_STORE",
             "--base-store contains native fixtures, which a governed guest cannot run", ""};
      return false;
    }
  }
  return true;
}

bool write_output(const Options& o, const std::string& text, Failure& err) {
  if (!o.has("--out")) return true;
  if (!write_any(o.get("--out"), to_bytes(text + "\n"))) {
    err = {"ERR_IO", "could not write " + o.get("--out"), ""};
    return false;
  }
  return true;
}

int cmd_shell(const Args& args) {
  Emitter em{"t81.ternaryos-shell.v1", wants_json(args)};
  Options o;
  Failure f;
  if (!parse_options(args,
                     {"--exec", "--script", "--session", "--root", "--principal", "--agent-id",
                      "--policy", "--out"},
                     {"--json", "--keep-going"}, o, f)) {
    return em.fail(f);
  }
  if (!o.positional.empty()) return em.fail({"ERR_USAGE", "unexpected " + o.positional[0], ""});
  SessionOptions s;
  if (!make_jail(o.get("--root"), s.jail, f) || !read_commands(o, s.commands, f)) {
    return em.fail(f);
  }
  if (o.has("--policy")) {
    std::string text;
    if (!read_policy(o.get("--policy"), text, f)) return em.fail(f);
    s.policy_text = text;
  }
  if (o.has("--session")) {
    s.session_dir = o.get("--session");
    if (!o.has("--root")) {
      std::error_code ec;
      s.session_dir = fs::absolute(s.session_dir, ec);
    }
  }
  s.principal = o.get("--principal", "agent");
  s.agent_id = o.get("--agent-id", s.principal);
  s.keep_going = o.has("--keep-going");
  const Batch b = run_session(s);
  if (!write_output(o, b.json, f)) return em.fail(f);
  return em.emit(b.json, b.text, b.exit_code);
}

int cmd_guest(const Args& args, const fs::path& build_dir, const fs::path& canon_root) {
  Emitter em{"t81.ternaryos-guest.v1", wants_json(args)};
  Options o;
  Failure f;
  if (!parse_options(
          args,
          {"--exec", "--script", "--program", "--session", "--policy", "--efi", "--qemu",
           "--firmware", "--firmware-vars", "--timeout", "--base-store", "--log", "--out"},
          {"--json"}, o, f)) {
    return em.fail(f);
  }
  if (!o.positional.empty()) return em.fail({"ERR_USAGE", "unexpected " + o.positional[0], ""});
  Governance gov;
  GuestConfig cfg;
  std::vector<std::string> cmds;
  std::vector<GuestProgram> programs;
  Bytes base;
  if (!governance_from(o, gov, f) || !guest_config(o, build_dir, cfg, f) ||
      !read_commands(o, cmds, f) || !base_store(o, base, f)) {
    return em.fail(f);
  }
  std::string script;
  Inputs inputs;
  std::uint64_t planned = static_cast<std::uint64_t>(gov.max_tier);
  for (auto& c : cmds) {
    c = trim(c);
    if (c.empty() || c.size() > 255 || std::any_of(c.begin(), c.end(), [](char ch) {
          const auto u = static_cast<unsigned char>(ch);
          return u < 0x20 || u > 0x7e;
        })) {
      return em.fail({"ERR_USAGE", "guest commands are 1-255 printable ASCII characters", ""});
    }
    if (!gate_guest_command(gov, c, f)) return em.fail(f);
    const auto w = words_of(c);
    std::uint64_t next = 0;
    if (w.size() > 1 && w[0] == "tier" && gov.denies("elevate") &&
        (w.size() != 2 || w[1].size() != 1 || !parse_u64(w[1], next))) {
      return em.fail({"ERR_USAGE", "tier must be 1-5", ""});
    }
    if (w.size() == 2 && w[0] == "tier" && parse_u64(w[1], next) && next >= 1 &&
        next <= static_cast<std::uint64_t>(gov.max_tier)) {
      if (next > planned && gov.denies("elevate")) {
        return em.fail(
            {"ERR_CAPABILITY", "policy denies the elevate capability", "ternaryos-deny:elevate"});
      }
      planned = next;
    }
    const std::size_t first = w[0] == "canonfs" ? 3 : 2;
    const std::string target = guest_run_target(c);
    if (!target.empty() && w.size() > first) {
      // Inputs are bound on the host, so each program takes one set per boot.
      std::vector<std::string> vals(w.begin() + static_cast<std::ptrdiff_t>(first), w.end());
      const auto [it, fresh] = inputs.emplace(target, vals);
      if (!fresh && it->second != vals) {
        return em.fail({"ERR_INPUT", target + " is given different inputs in one guest run", ""});
      }
      script += (first == 3 ? "canonfs run " : "run ") + target + "\n";
      continue;
    }
    script += c + "\n";
  }
  if (script.size() > subset::kScriptSectors * 512) {
    return em.fail({"ERR_USAGE", "guest script exceeds 8 KiB", ""});
  }
  if (!guest_programs(o, gov, canon_root, programs, f, inputs) || !resolve_guest_config(cfg, f)) {
    return em.fail(f);
  }
  for (const auto& [name, args] : inputs) {
    if (std::none_of(programs.begin(), programs.end(),
                     [&](const GuestProgram& p) { return p.name == name; })) {
      return em.fail({"ERR_INPUT", "no --program named " + name + " for these inputs", ""});
    }
  }
  GuestRun g;
  const bool ran =
      run_guest(cfg, build_store_image(gov, programs, subset::kFlagScript, script, base), g, f);
  if (o.has("--log") && !write_any(o.get("--log"), to_bytes(g.log))) {
    return em.fail({"ERR_IO", "could not write " + o.get("--log"), ""});
  }
  if (!ran) return em.fail(f, 2);
  if (g.policy_digest != gov.digest) {
    return em.fail({"ERR_GUEST_POLICY", "guest did not report the session policy", ""}, 2);
  }
  if (!g.script_done || g.outputs.empty() || g.outputs.size() > cmds.size()) {
    return em.fail({"ERR_GUEST", "guest did not complete the script", ""}, 2);
  }
  int exit_code = 0;
  bool exited = false;
  for (const auto& raw : split_lines(g.outputs.back())) {
    const std::string line = trim(raw);
    std::uint64_t code = 0;
    if (line.starts_with("exit code ") && parse_u64(line.substr(10), code) && code <= 255) {
      exited = true;
      exit_code = static_cast<int>(code);
    }
  }
  if (g.outputs.size() < cmds.size() && !exited) {
    return em.fail({"ERR_GUEST", "guest did not run every command", ""}, 2);
  }

  bool all_ok = true;
  std::string first_code;
  std::vector<std::string> results;
  std::string text;
  for (std::size_t i = 0; i < g.outputs.size(); ++i) {
    std::string status = guest_command_status(g.outputs[i]);
    const std::string target = guest_run_target(cmds[i]);
    if (status == "ok" && !target.empty()) {
      // A successful run must have produced an execution the host can check.
      bool seen = false;
      for (std::size_t k = 0; k < g.results.size(); ++k) {
        seen = seen || (g.result_commands[k] == i && g.result_names[k] == target);
      }
      if (!seen) status = "failed";
    }
    const bool good = status == "ok";
    if (!good && all_ok) {
      first_code = "ERR_GUEST_" + status;
      for (char& ch : first_code)
        ch = static_cast<char>(std::toupper(static_cast<unsigned char>(ch)));
    }
    all_ok = all_ok && good;
    results.push_back(Obj()
                          .str("command", cmds[i])
                          .flag("ok", good)
                          .str("status", status)
                          .str("output", g.outputs[i])
                          .done());
    text += "> " + cmds[i] + " [" + status + "]\n" + g.outputs[i];
  }
  // Track the guest tier so each result is compared at the budget it ran under.
  const auto max_tier = static_cast<std::uint32_t>(gov.max_tier);
  std::vector<std::uint64_t> budgets;
  std::uint32_t tier = max_tier;
  for (std::size_t i = 0; i < g.outputs.size(); ++i) {
    budgets.push_back(subset::tier_budget(gov.max_steps, tier, max_tier));
    const std::string line = trim(g.outputs[i]);
    std::uint64_t next = 0;
    if (cmds[i].starts_with("tier ") && line.starts_with("tier ok ") &&
        parse_u64(line.substr(8, 1), next) && next >= 1 && next <= max_tier) {
      tier = static_cast<std::uint32_t>(next);
    }
  }
  std::vector<std::string> execs;
  bool agree = true;
  for (std::size_t i = 0; i < g.results.size(); ++i) {
    bool match = false;
    std::string bound;
    const std::uint64_t budget = budgets.at(g.result_commands[i]);
    for (const auto& p : programs) {
      if (p.name == g.result_names[i]) {
        bound = p.inputs;
        Execution expected = p.expected;
        if (budget != gov.max_steps &&
            !evaluate_guest_program(p, budget, gov.max_stack, expected, f)) {
          return em.fail(f, 2);
        }
        match =
            same_result(expected, g.results[i]) && g.result_digests[i] == p.digest.substr(0, 64);
      }
    }
    agree = agree && match;
    Obj x;
    x.str("name", g.result_names[i])
        .num("budget", static_cast<std::int64_t>(budget))
        .flag("matches_host", match)
        .raw("execution", g.results[i].json());
    if (!bound.empty()) x.raw("inputs", bound);
    execs.push_back(x.done());
  }
  all_ok = all_ok && agree && exit_code == 0;
  const int rc = exit_code != 0 ? exit_code : (all_ok ? 0 : 1);
  const std::string receipt =
      make_receipt("guest-shell", Obj()
                                      .str("plane", "qemu-guest")
                                      .str("policy_sha3_512", "sha3-512:" + gov.digest)
                                      .str("efi_sha3_512", "sha3-512:" + g.efi_digest)
                                      .str("store_sha3_512", "sha3-512:" + g.store_digest)
                                      .raw("results", json_array(results))
                                      .raw("executions", json_array(execs))
                                      .done());
  Obj head;
  head.str("schema", em.schema).flag("ok", all_ok).num("exit_code", rc);
  if (!all_ok) {
    head.str("code", !first_code.empty() ? first_code : !agree ? "ERR_GUEST_MISMATCH" : "ERR_EXIT");
  }
  const std::string j = head.str("plane", "qemu-guest")
                            .flag("powered_off", g.powered_off)
                            .raw("results", json_array(results))
                            .raw("executions", json_array(execs))
                            .raw("receipt", receipt)
                            .done();
  if (!write_output(o, j, f)) return em.fail(f);
  return em.emit(j, text, rc);
}

int cmd_store(const Args& args, const fs::path& canon_root) {
  Emitter em{"t81.ternaryos-store.v1", wants_json(args)};
  Options o;
  Failure f;
  if (!parse_options(args,
                     {"--program", "--session", "--input", "--policy", "--out", "--base-store"},
                     {"--json", "--autorun"}, o, f)) {
    return em.fail(f);
  }
  if (!o.positional.empty()) return em.fail({"ERR_USAGE", "unexpected " + o.positional[0], ""});
  if (!o.has("--out") || !o.has("--program")) {
    return em.fail({"ERR_USAGE", "--program and --out are required", ""});
  }
  Governance gov;
  std::vector<GuestProgram> programs;
  Bytes base;
  Inputs inputs;
  for (const auto& spec : o.all("--input")) {
    const auto eq = spec.find('=');
    if (eq == std::string::npos || !valid_name(spec.substr(0, eq))) {
      return em.fail({"ERR_USAGE", "--input takes <program>=<value>", ""});
    }
    inputs[spec.substr(0, eq)].push_back(spec.substr(eq + 1));
  }
  if (!governance_from(o, gov, f) || !base_store(o, base, f) ||
      !guest_programs(o, gov, canon_root, programs, f, inputs)) {
    return em.fail(f);
  }
  for (const auto& [name, vals] : inputs) {
    if (std::none_of(programs.begin(), programs.end(),
                     [&](const GuestProgram& p) { return p.name == name; })) {
      return em.fail({"ERR_INPUT", "no --program named " + name + " for these inputs", ""});
    }
  }
  const Bytes img =
      build_store_image(gov, programs, o.has("--autorun") ? subset::kFlagAutorun : 0u, "", base);
  if (!write_any(o.get("--out"), img)) return em.fail({"ERR_IO", "could not write store", ""});
  std::vector<std::string> items;
  for (const auto& p : programs) items.push_back(program_json(p));
  return em.emit(Obj()
                     .str("schema", em.schema)
                     .flag("ok", true)
                     .str("path", o.get("--out"))
                     .str("store_sha3_512", "sha3-512:" + sha_hex(img))
                     .str("policy_sha3_512", "sha3-512:" + gov.digest)
                     .raw("programs", json_array(items))
                     .done(),
                 "wrote " + o.get("--out"));
}

int cmd_image(const Args& args, const fs::path& build_dir) {
  Emitter em{"t81.ternaryos-image.v1", wants_json(args)};
  Options o;
  Failure f;
  if (!parse_options(args, {"--efi", "--out"}, {"--json"}, o, f)) return em.fail(f);
  if (!o.positional.empty() || o.has("--policy")) {
    return em.fail({"ERR_USAGE", "image accepts only --efi, --out, and --json", ""});
  }
  if (!o.has("--out")) return em.fail({"ERR_USAGE", "--out is required", ""});
  const fs::path efi_path = o.has("--efi") ? fs::path(o.get("--efi")) : default_efi_path(build_dir);
  Bytes efi, img;
  if (!read_any(efi_path, efi)) {
    return em.fail({"ERR_EFI_NOT_FOUND", "EFI image not found at " + efi_path.string(), ""});
  }
  if (!build_boot_image(efi, img, f)) return em.fail(f);
  if (!write_any(o.get("--out"), img)) return em.fail({"ERR_IO", "could not write image", ""});
  return em.emit(Obj()
                     .str("schema", em.schema)
                     .flag("ok", true)
                     .str("path", o.get("--out"))
                     .str("efi_sha3_512", "sha3-512:" + sha_hex(efi))
                     .str("image_sha3_512", "sha3-512:" + sha_hex(img))
                     .done(),
                 "wrote " + o.get("--out"));
}

int cmd_verify(const Args& args) {
  Emitter em{"t81.ternaryos-verify.v1", wants_json(args)};
  Options o;
  Failure f;
  if (!parse_options(args, {}, {"--json"}, o, f)) return em.fail(f);
  if (o.positional.size() != 1 || o.has("--policy") || o.has("--out")) {
    return em.fail({"ERR_USAGE", "usage: t81 ternaryos verify <receipt.json>", ""});
  }
  Bytes b;
  if (!read_any(o.positional[0], b)) return em.fail({"ERR_IO", "could not read receipt", ""});
  std::string text = to_text(b);
  JsonNode node;
  if (parse_json(text, node)) {
    if (const JsonNode* r = field(node, "receipt"); r && r->kind == JsonNode::Kind::Object) {
      text = r->raw;
    }
  }
  if (!verify_receipt(text, f)) return em.fail(f);
  return em.emit(Obj()
                     .str("schema", em.schema)
                     .flag("ok", true)
                     .flag("verified", true)
                     .str("signature", "unsigned")
                     .done(),
                 "receipt digest verified (unsigned)");
}

}  // namespace

int run_ternaryos_command(const Args& args, const std::filesystem::path& build_dir,
                          const std::filesystem::path& canonfs_root) {
  if (args.command_args.empty() || args.command_args[0] == "help") {
    return emit_help([] { print_help_ternaryos(); });
  }
  const std::string& sub = args.command_args[0];
  try {
    if (sub == "shell") return cmd_shell(args);
    if (sub == "guest") return cmd_guest(args, build_dir, canonfs_root);
    if (sub == "store") return cmd_store(args, canonfs_root);
    if (sub == "image") return cmd_image(args, build_dir);
    if (sub == "verify") return cmd_verify(args);
    if (sub == "commands") {
      Emitter em{"t81.ternaryos-commands.v1", wants_json(args)};
      Options o;
      Failure f;
      if (!parse_options(args, {}, {"--json"}, o, f)) return em.fail(f);
      if (!o.positional.empty() || o.has("--policy") || o.has("--out")) {
        return em.fail({"ERR_USAGE", "commands accepts only --json", ""});
      }
      return em.emit(command_catalog_json(), command_catalog_text());
    }
  } catch (const std::exception& e) {
    return Emitter{"t81.ternaryos-error.v1", wants_json(args)}.fail({"ERR_INTERNAL", e.what(), ""});
  }
  return Emitter{"t81.ternaryos-error.v1", wants_json(args)}.fail(
      {"ERR_USAGE", "unknown subcommand " + sub + "; run 't81 help ternaryos'", ""});
}

int run_enclave_command(const Args& args, const std::filesystem::path& build_dir,
                        const std::filesystem::path& canonfs_root) {
  if (args.command_args.empty() || args.command_args[0] == "help") {
    return emit_help([] { print_help_enclave(); });
  }
  Emitter em{"t81.enclave-run.v1", wants_json(args)};
  if (args.command_args[0] != "run") {
    return em.fail(
        {"ERR_USAGE", "unknown subcommand " + args.command_args[0] + " (expected run)", ""});
  }
  try {
    Options o;
    Failure f;
    if (!parse_options(args,
                       {"--payload", "--input", "--policy", "--efi", "--qemu", "--firmware",
                        "--firmware-vars", "--timeout", "--canonfs-root", "--log", "--out"},
                       {"--dry-run", "--json", "--allow-host-exec"}, o, f)) {
      return em.fail(f);
    }
    if (!o.positional.empty()) return em.fail({"ERR_USAGE", "unexpected " + o.positional[0], ""});
    if (!o.has("--payload") || !o.has("--policy")) {
      return em.fail({"ERR_USAGE", "--payload and --policy are required (fail-closed)", ""});
    }
    const std::string payload_ref = o.get("--payload");
    const fs::path canon_root =
        o.has("--canonfs-root") ? fs::path(o.get("--canonfs-root")) : canonfs_root;
    Governance gov;
    GuestConfig cfg;
    if (!governance_from(o, gov, f) || !guest_config(o, build_dir, cfg, f)) return em.fail(f);
    if (!gate_command(gov, "enclave run " + payload_ref, f)) return em.fail(f);
    if (gov.denies("run")) {
      return em.fail({"ERR_CAPABILITY", "policy denies the run capability", "ternaryos-deny:run"});
    }

    Payload payload;
    Failure load_err;
    const bool loaded = load_payload(payload_ref, canon_root, gov, payload, load_err);
    if (!loaded && load_err.code.starts_with("ERR_POLICY")) return em.fail(load_err);
    if (loaded && !gov.program_pinned(payload.digest)) {
      return em.fail(
          {"ERR_PROGRAM_NOT_PINNED", "payload is not pinned by policy", "require-prog-sha3-512"});
    }

    Obj head;
    head.str("schema", em.schema)
        .str("classification", "experimental_governed_non_dcp")
        .str("payload_ref", payload_ref)
        .str("policy_sha3_512", "sha3-512:" + gov.digest)
        .str("efi_path", cfg.efi.generic_string());

    if (o.has("--dry-run")) {
      std::string cmd;
      for (const auto& a : qemu_argv(cfg, "<vars>", "<boot.img>", "<store.img>")) {
        cmd += (cmd.empty() ? "" : " ") + a;
      }
      std::error_code ec;
      head.flag("ok", true)
          .str("mode", "dry_run")
          .str("isolation", "qemu-guest-el1-subset")
          .str("payload_status", loaded ? "resolved" : load_err.code)
          .flag("efi_present", fs::is_regular_file(cfg.efi, ec))
          .num("timeout_s", cfg.timeout_s)
          .str("qemu_cmd", cmd);
      std::string support;
      if (loaded) {
        head.str("program_sha3_512", "sha3-512:" + payload.digest);
        Execution probe;
        GuestProgram g;
        Failure why;
        const bool supported = bind_inputs(payload, o.all("--input"), why) &&
                               execute_host(payload, gov, gov.max_steps, probe, why) &&
                               prepare_guest_program(payload, gov, probe, "payload", g, why);
        head.flag("guest_supported", supported);
        if (!supported) head.str("guest_unsupported_reason", why.message);
        support =
            "\n  guest_supported: " + (supported ? std::string("yes") : "no (" + why.message + ")");
      }
      const std::string j = head.done();
      if (!write_output(o, j, f)) return em.fail(f);
      return em.emit(j, "TernaryOS Enclave Runner (dry-run, Experimental / Governed non-DCP)\n"
                        "  payload: " +
                            payload_ref + " (" +
                            (loaded ? std::string("resolved") : load_err.code) +
                            ")\n"
                            "  policy_sha3_512: sha3-512:" +
                            gov.digest + support + "\n  qemu_cmd: " + cmd);
    }
    if (!loaded) return em.fail(load_err);

    Execution host;
    if (!bind_inputs(payload, o.all("--input"), f) ||
        !execute_host(payload, gov, gov.max_steps, host, f)) {
      return em.fail(f);
    }
    if (!host.ok) {
      return em.fail({"ERR_VM_TRAP",
                      "payload failed in T81VM with " + host.status +
                          (host.detail.empty() ? "" : ": " + host.detail),
                      ""});
    }
    GuestProgram program;
    Failure prep;
    const bool guest_ok = prepare_guest_program(payload, gov, host, "payload", program, prep);
    if (!guest_ok && !o.has("--allow-host-exec")) return em.fail(prep);

    Obj body;
    body.str("program_sha3_512", "sha3-512:" + payload.digest)
        .str("policy_sha3_512", "sha3-512:" + gov.digest)
        .raw("host_execution", host.json());
    if (!payload.inputs.empty()) {
      body.raw("inputs", payload.inputs)
          .str("bound_program_sha3_512", "sha3-512:" + payload.bound_digest);
    }
    std::string plane = "host-t81vm";
    std::string isolation = "host-t81vm-policy";
    if (guest_ok) {
      if (!resolve_guest_config(cfg, f)) return em.fail(f);
      GuestRun g;
      const bool ran =
          run_guest(cfg, build_store_image(gov, {program}, subset::kFlagAutorun, ""), g, f);
      if (o.has("--log") && !write_any(o.get("--log"), to_bytes(g.log))) {
        return em.fail({"ERR_IO", "could not write " + o.get("--log"), ""});
      }
      if (!ran) return em.fail(f, 2);
      if (g.policy_digest != gov.digest) {
        return em.fail({"ERR_GUEST_POLICY", "guest did not report the session policy", ""}, 2);
      }
      if (g.results.size() != 1 || g.result_digests[0] != payload.digest.substr(0, 64) ||
          !same_result(g.results[0], host)) {
        return em.fail({"ERR_GUEST_MISMATCH", "guest result does not match T81VM", ""}, 2);
      }
      plane = "qemu-guest";
      isolation = "qemu-guest-el1-subset";
      body.str("efi_sha3_512", "sha3-512:" + g.efi_digest)
          .str("store_sha3_512", "sha3-512:" + g.store_digest)
          .flag("guest_powered_off", g.powered_off)
          .raw("guest_execution", g.results[0].json());
    } else {
      body.str("guest_skipped_reason", prep.message);
    }
    body.str("plane", plane).str("isolation", isolation);
    const std::string receipt = make_receipt("enclave-run", body.done());
    head.flag("ok", true)
        .str("mode", "run")
        .str("plane", plane)
        .str("isolation", isolation)
        .str("program_sha3_512", "sha3-512:" + payload.digest)
        .raw("execution", host.json())
        .raw("receipt", receipt);
    const std::string j = head.done();
    if (!write_output(o, j, f)) return em.fail(f);
    std::string text = "TernaryOS enclave run (" + plane + ")\n";
    for (const auto& line : host.output) text += line + "\n";
    text +=
        "r2=" + std::to_string(host.r2) + " steps=" + std::to_string(host.steps) + "\n" + receipt;
    return em.emit(j, text);
  } catch (const std::exception& e) {
    return em.fail({"ERR_INTERNAL", e.what(), ""});
  }
}
