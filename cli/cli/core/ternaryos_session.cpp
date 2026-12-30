#include "cli/cli/core/ternaryos_core.hpp"

#include "t81/canonfs/canon_driver.hpp"
#include "t81/config.hpp"

#include <algorithm>
#include <cctype>
#include <memory>
#include <set>
#include <span>
#include <stdexcept>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#else
#include <fcntl.h>
#include <sys/file.h>
#include <unistd.h>
#endif

namespace t81::cli::ternos {

namespace {

constexpr std::uint64_t kMaxObject = 4ull << 20;
constexpr std::size_t kMaxObjects = 512;
constexpr std::size_t kMaxHistory = 1024;
constexpr std::size_t kMaxCommands = 256;
constexpr std::size_t kMaxCommandBytes = 64 * 1024;
constexpr std::size_t kKeepReceipts = 64;
constexpr std::size_t kKeepCheckpoints = 16;
constexpr std::size_t kMaxBatchBytes = 4 * 1024 * 1024;
constexpr std::size_t kMaxMcpSessions = 32;

bool internal_kind(const std::string& kind) { return kind == "receipt" || kind == "checkpoint"; }

struct Spec {
  const char* name;
  const char* usage;
  const char* summary;
  const char* capability;
  bool operator_help;
  bool guest;
};

const Spec kSpecs[] = {
    {"help", "help [operator]", "list commands", "read", false, true},
    {"uname", "uname", "show the shell identity", "read", false, true},
    {"version", "version", "show the T81 version", "read", false, true},
    {"ls", "ls [dir]", "list session objects", "read", false, true},
    {"cd", "cd <dir>", "change directory (/, /source, /program, /data, /receipt)", "read", false,
     true},
    {"cat", "cat <ref>", "show an object's contents", "read", false, true},
    {"hash", "hash <ref>", "show an object's digests", "read", false, true},
    {"put", "put <name> <text>", "store text as a named object", "write", false, false},
    {"import", "import <path> [name]", "copy a workspace file into the session", "write", false,
     false},
    {"export", "export <ref> <path>", "write an object to a new workspace file", "export", false,
     false},
    {"compile", "compile <ref> [name]", "compile stored T81Lang source to TISC", "write", false,
     false},
    {"run", "run <ref> [inputs...]", "execute a stored program in T81VM under policy", "run", false,
     true},
    {"rm", "rm <name>", "remove a named object", "remove", false, false},
    {"policy", "policy", "show the immutable session policy", "read", false, true},
    {"service", "service list|show <id>|define <id> <ref>|start <id> [inputs...]|remove <id>",
     "manage services bound to stored programs", "read", false, true},
    {"tier", "tier [n]", "show or change the session tier budget", "read", false, true},
    {"session", "session status|checkpoint|diff <ref>", "inspect and compare session state", "read",
     false, false},
    {"history", "history", "list executed commands", "read", false, false},
    {"canonfs", "canonfs [ls]", "show the session object store", "read", false, true},
    {"receipt", "receipt [ref]", "list or verify execution receipts", "read", false, false},
    {"whoami", "whoami", "show the session principal and capabilities", "read", false, false},
    {"studio", "studio", "report how to open the studio TUI", "read", true, true},
    {"agent", "agent", "report how to open the agent TUI", "read", true, true},
    {"exit", "exit [code]", "end the batch with an exit code", "read", false, true},
};

const char* const kGuestOnly[] = {"status", "threads", "sched", "faults",
                                  "gov",    "irq",     "el0",   "waits"};
const char* const kCaps[] = {"read", "write", "run", "export", "remove", "service", "elevate"};
const char* const kKinds[] = {"source", "program", "data", "receipt", "checkpoint"};

const Spec* find_spec(const std::string& name) {
  for (const auto& s : kSpecs) {
    if (name == s.name) return &s;
  }
  return nullptr;
}

std::string spec_json(const Spec& s) {
  return Obj()
      .str("name", s.name)
      .str("usage", s.usage)
      .str("summary", s.summary)
      .str("capability", s.capability)
      .flag("operator", s.operator_help)
      .flag("guest", s.guest)
      .done();
}

bool tokenize(const std::string& line, std::vector<std::string>& words) {
  std::string cur;
  bool in_q = false, have = false;
  for (std::size_t i = 0; i < line.size(); ++i) {
    const char c = line[i];
    if (in_q) {
      if (c == '\\' && i + 1 < line.size()) {
        const char n = line[++i];
        cur.push_back(n == 'n' ? '\n' : n == 't' ? '\t' : n);
      } else if (c == '"') {
        in_q = false;
      } else {
        cur.push_back(c);
      }
    } else if (c == '"') {
      in_q = have = true;
    } else if (std::isspace(static_cast<unsigned char>(c))) {
      if (have) words.push_back(cur);
      cur.clear();
      have = false;
    } else {
      cur.push_back(c);
      have = true;
    }
  }
  if (in_q) return false;
  if (have) words.push_back(cur);
  return true;
}

std::string ref_text(const t81::canonfs::CanonRef& r) {
  return "obj:" + hex_of(r.hash.h.bytes.data(), 32);
}

bool parse_ref(const std::string& text, t81::canonfs::CanonRef& r) {
  if (!text.starts_with("obj:") || text.size() != 68) return false;
  Bytes b;
  if (!mcp_detail::decode_hex_bytes(text.substr(4), b)) return false;
  std::copy(b.begin(), b.end(), r.hash.h.bytes.begin());
  return true;
}

struct Entry {
  std::string ref;
  std::string kind;
  std::uint64_t size = 0;
  std::vector<Param> params;
};

struct Service {
  std::string ref;
  std::string last_receipt;
  std::vector<Param> params;
};

struct Result {
  bool ok = true;
  std::string code = "OK";
  std::string message;
  std::string data = "{}";
  std::string rule;
  int trit = 1;
};

Result ok(std::string message, std::string data = "{}") {
  Result r;
  r.message = std::move(message);
  r.data = std::move(data);
  return r;
}

Result bad(std::string code, std::string message, std::string rule = {}, int trit = -1) {
  Result r;
  r.ok = false;
  r.code = std::move(code);
  r.message = std::move(message);
  r.rule = std::move(rule);
  r.trit = trit;
  return r;
}

Result bad(const Failure& f) {
  Result r = bad(f.code, f.message, f.rule);
  if (f.code == "ERR_COMPILE") r.data = compile_diagnostics_json(f.message);
  return r;
}

std::string service_json(const std::string& id, const Service& s) {
  Obj o;
  o.str("id", id).str("ref", s.ref).str("last_receipt", s.last_receipt);
  if (!s.params.empty()) o.raw("params", params_json(s.params));
  return o.done();
}

Result denied(const Verdict& v, const std::string& what) {
  return v.trit == 0 ? bad("ERR_POLICY_DEFERRED", what + " needs operator approval", v.rule, 0)
                     : bad("ERR_POLICY_DENIED", what + " is denied by policy", v.rule);
}

class Session {
public:
  explicit Session(const SessionOptions& o) : opt_(o) {}

  bool open(Failure& err);
  Batch run();

private:
  const SessionOptions& opt_;
  std::unique_ptr<TempDir> temp_;
  fs::path dir_;
  std::unique_ptr<t81::canonfs::Driver> store_;
  Governance gov_;
  std::set<std::string> caps_;
  std::map<std::string, Entry> objects_;
  std::map<std::string, Service> services_;
  std::vector<std::string> history_;
  std::string cwd_ = "/";
  int tier_ = 5;
  std::uint64_t seq_ = 0;
  bool exited_ = false;
  int exit_code_ = 0;

  std::uint64_t budget() const {
    return t81::ternaryos::subset::tier_budget(gov_.max_steps, static_cast<std::uint32_t>(tier_),
                                               static_cast<std::uint32_t>(gov_.max_tier));
  }

  std::string state_json() const;
  bool restore(const JsonNode& n);
  std::string store_bytes(const Bytes& b);
  bool load_bytes(const std::string& ref, Bytes& out);
  bool resolve(const std::string& key, Entry& e, std::string& name);
  Result put_object(const std::string& name, const std::string& kind, const Bytes& b);
  Result need(const std::string& cap) const;
  bool workspace_path(const std::string& path, fs::path& out, Result& r);
  Result exec(const std::vector<std::string>& w);
  Result do_run(const Entry& e, const std::string& label, std::string* receipt_ref,
                const std::vector<std::string>& inputs);
  void prune(const std::string& kind, std::size_t keep);
  std::string entry_json(const std::string& name, const Entry& e) const;
  std::string snapshot_json() const;
  std::string principal_json() const;
};

std::string Session::entry_json(const std::string& name, const Entry& e) const {
  Obj o;
  o.str("name", name)
      .str("ref", e.ref)
      .str("kind", e.kind)
      .num("size", static_cast<std::int64_t>(e.size));
  if (!e.params.empty()) o.raw("params", params_json(e.params));
  return o.done();
}

std::string Session::principal_json() const {
  return Obj()
      .str("role", opt_.principal)
      .str("id", opt_.agent_id)
      .str("identity", "declared_by_launcher")
      .raw("capabilities", json_strings(std::vector<std::string>(caps_.begin(), caps_.end())))
      .done();
}

std::string Session::snapshot_json() const {
  std::vector<std::string> objs, svcs;
  for (const auto& [name, e] : objects_) {
    if (e.kind != "checkpoint") objs.push_back(entry_json(name, e));
  }
  for (const auto& [id, s] : services_) {
    svcs.push_back(service_json(id, s));
  }
  return Obj()
      .str("cwd", cwd_)
      .num("tier", tier_)
      .raw("objects", json_array(objs))
      .raw("services", json_array(svcs))
      .done();
}

std::string Session::state_json() const {
  std::vector<std::string> objs, svcs;
  for (const auto& [name, e] : objects_) objs.push_back(entry_json(name, e));
  for (const auto& [id, s] : services_) {
    svcs.push_back(service_json(id, s));
  }
  return Obj()
      .str("schema", "t81.ternaryos-session.v1")
      .str("policy", gov_.text)
      .str("policy_sha3_512", gov_.digest)
      .str("principal", opt_.principal)
      .str("agent_id", opt_.agent_id)
      .str("cwd", cwd_)
      .num("tier", tier_)
      .num("seq", static_cast<std::int64_t>(seq_))
      .raw("objects", json_array(objs))
      .raw("services", json_array(svcs))
      .raw("history", json_strings(history_))
      .done();
}

bool Session::restore(const JsonNode& n) {
  using mcp_detail::arg_str;
  cwd_ = arg_str(n, "cwd");
  std::uint64_t tier = 0;
  if (!mcp_detail::arg_u64(n, "tier", 0, tier) || tier < 1 ||
      tier > static_cast<std::uint64_t>(gov_.max_tier)) {
    return false;
  }
  tier_ = static_cast<int>(tier);
  if (!mcp_detail::arg_u64(n, "seq", 0, seq_)) return false;
  const JsonNode* objs = field(n, "objects");
  const JsonNode* svcs = field(n, "services");
  const JsonNode* hist = field(n, "history");
  if (!objs || !svcs || !hist || cwd_.empty()) return false;
  for (const auto& o : objs->arr) {
    Entry e;
    e.ref = arg_str(o, "ref");
    e.kind = arg_str(o, "kind");
    t81::canonfs::CanonRef r;
    const std::string name = arg_str(o, "name");
    if (!valid_name(name) || !parse_ref(e.ref, r) || !mcp_detail::arg_u64(o, "size", 0, e.size)) {
      return false;
    }
    e.params = params_from_json(field(o, "params"));
    objects_[name] = e;
  }
  for (const auto& s : svcs->arr) {
    services_[arg_str(s, "id")] = {arg_str(s, "ref"), arg_str(s, "last_receipt"),
                                   params_from_json(field(s, "params"))};
  }
  for (const auto& h : hist->arr) history_.push_back(h.str);
  return true;
}

bool Session::open(Failure& err) {
  auto fail = [&](std::string code, std::string msg, std::string rule = {}) {
    err = {std::move(code), std::move(msg), std::move(rule)};
    return false;
  };
  if (opt_.principal != "agent" && opt_.principal != "operator") {
    return fail("ERR_PRINCIPAL", "principal must be agent or operator");
  }
  if (!valid_name(opt_.agent_id)) return fail("ERR_PRINCIPAL", "invalid agent id");

  std::error_code ec;
  if (opt_.session_dir.empty()) {
    temp_ = std::make_unique<TempDir>();
    dir_ = temp_->path();
  } else {
    if (!opt_.jail.resolve(opt_.session_dir, dir_)) {
      return fail("ERR_PATH_JAIL", "session directory is outside the workspace root");
    }
    fs::create_directories(dir_, ec);
    if (ec) return fail("ERR_SESSION_IO", "could not create session directory");
  }
  for (const char* child : {"session.json", "store", "internal"}) {
    if (fs::is_symlink(dir_ / child, ec)) {
      return fail("ERR_SESSION_IO", std::string(child) + " must not be a symlink");
    }
  }

  JsonNode saved;
  const bool resume = fs::exists(dir_ / "session.json", ec);
  std::string policy_text = opt_.policy_text.value_or(default_policy_text());
  if (resume) {
    Bytes raw;
    if (!read_any(dir_ / "session.json", raw) || !parse_json(to_text(raw), saved) ||
        mcp_detail::arg_str(saved, "schema") != "t81.ternaryos-session.v1") {
      return fail("ERR_SESSION_INVALID", "session.json is unreadable");
    }
    const std::string stored = mcp_detail::arg_str(saved, "policy");
    if (sha_hex(stored) != mcp_detail::arg_str(saved, "policy_sha3_512")) {
      return fail("ERR_SESSION_INVALID", "stored session policy does not match its digest");
    }
    if (opt_.policy_text && *opt_.policy_text != stored) {
      return fail("ERR_SESSION_POLICY", "session is bound to a different policy");
    }
    if (mcp_detail::arg_str(saved, "principal") != opt_.principal ||
        mcp_detail::arg_str(saved, "agent_id") != opt_.agent_id) {
      return fail("ERR_SESSION_PRINCIPAL", "session is bound to a different principal");
    }
    policy_text = stored;
  }
  if (!load_governance(policy_text, gov_, err)) return false;

  const auto agents = gov_.get("ternaryos-agent");
  if (!agents.empty() && std::find(agents.begin(), agents.end(), opt_.agent_id) == agents.end()) {
    return fail("ERR_PRINCIPAL_DENIED", "agent id is not admitted by policy", "ternaryos-agent");
  }
  std::set<std::string> known(std::begin(kCaps), std::end(kCaps));
  if (opt_.principal == "operator") {
    caps_ = known;
  } else {
    caps_ = {"read", "write", "run"};
    for (const auto& c : gov_.get("ternaryos-grant")) {
      if (!known.count(c)) return fail("ERR_POLICY_INVALID", "unknown capability", c);
      caps_.insert(c);
    }
  }
  for (const auto& c : gov_.get("ternaryos-deny")) {
    if (!known.count(c)) return fail("ERR_POLICY_INVALID", "unknown capability", c);
    caps_.erase(c);
  }

  tier_ = gov_.max_tier;
  if (resume && !restore(saved)) return fail("ERR_SESSION_INVALID", "session state is invalid");
  store_ = t81::canonfs::make_persistent_driver(dir_ / "store");
  return true;
}

std::string Session::store_bytes(const Bytes& b) {
  auto res = store_->write_object(
      t81::canonfs::ObjectType::RawBlock,
      std::span<const std::byte>(reinterpret_cast<const std::byte*>(b.data()), b.size()));
  if (!res) throw std::runtime_error("could not store object");
  return ref_text(res.value());
}

bool Session::load_bytes(const std::string& ref, Bytes& out) {
  t81::canonfs::CanonRef r;
  if (!parse_ref(ref, r)) return false;
  const fs::path local = dir_ / "internal" / ref.substr(4);
  std::error_code ec;
  if (fs::is_regular_file(local, ec) && !fs::is_symlink(local, ec)) {
    return read_any(local, out, kMaxObject) && sha_hex(out).substr(0, 64) == ref.substr(4);
  }
  auto res = store_->read_object_bytes(r);
  if (!res) return false;
  out.clear();
  for (std::byte b : res.value()) out.push_back(std::to_integer<std::uint8_t>(b));
  return true;
}

bool Session::resolve(const std::string& key, Entry& e, std::string& name) {
  std::string k = key;
  if (k.starts_with("@")) k.erase(0, 1);
  if (k.starts_with("/")) {
    const auto slash = k.rfind('/');
    k = k.substr(slash + 1);
  }
  if (const auto it = objects_.find(k); it != objects_.end()) {
    e = it->second;
    name = it->first;
    return true;
  }
  for (const auto& [n, entry] : objects_) {
    if (entry.ref == key) {
      e = entry;
      name = n;
      return true;
    }
  }
  return false;
}

Result Session::put_object(const std::string& name, const std::string& kind, const Bytes& b) {
  if (!valid_name(name)) return bad("ERR_NAME", "names are 1-64 of [A-Za-z0-9._-]");
  const bool internal = internal_kind(kind);
  if (!internal && (name.starts_with("receipt-") || name.starts_with("checkpoint-"))) {
    return bad("ERR_NAME", "receipt- and checkpoint- names are reserved");
  }
  if (b.empty()) return bad("ERR_EMPTY", "cannot store an empty object");
  if (b.size() > kMaxObject) return bad("ERR_TOO_LARGE", "object exceeds 4 MiB");
  Entry e;
  e.kind = kind;
  e.size = b.size();
  if (internal) {
    // Receipts and checkpoints live outside CanonFS so old ones can be removed.
    e.ref = "obj:" + sha_hex(b).substr(0, 64);
    std::error_code ec;
    fs::create_directories(dir_ / "internal", ec);
    if (ec || !write_any(dir_ / "internal" / e.ref.substr(4), b)) {
      return bad("ERR_SESSION_IO", "could not store " + name);
    }
    objects_[name] = e;
    prune(kind, kind == "receipt" ? kKeepReceipts : kKeepCheckpoints);
    return ok(name + " " + e.ref, entry_json(name, e));
  }
  const auto used = std::count_if(objects_.begin(), objects_.end(),
                                  [](const auto& kv) { return !internal_kind(kv.second.kind); });
  if (!objects_.count(name) && static_cast<std::size_t>(used) >= kMaxObjects) {
    return bad("ERR_STORE_FULL", "session object limit reached");
  }
  e.ref = store_bytes(b);
  objects_[name] = e;
  return ok(name + " " + e.ref, entry_json(name, e));
}

void Session::prune(const std::string& kind, std::size_t keep) {
  std::vector<std::pair<std::uint64_t, std::string>> items;
  for (const auto& [name, e] : objects_) {
    if (e.kind != kind) continue;
    std::uint64_t n = 0;
    const auto dash = name.rfind('-');
    if (dash != std::string::npos) parse_u64(std::string_view(name).substr(dash + 1), n);
    items.emplace_back(n, name);
  }
  if (items.size() <= keep) return;
  std::sort(items.begin(), items.end());
  for (std::size_t i = 0; i + keep < items.size(); ++i) {
    const std::string ref = objects_[items[i].second].ref;
    objects_.erase(items[i].second);
    std::error_code ec;
    fs::remove(dir_ / "internal" / ref.substr(4), ec);
    for (auto& [id, s] : services_) {
      if (s.last_receipt == ref) s.last_receipt.clear();
    }
  }
}

Result Session::need(const std::string& cap) const {
  if (caps_.count(cap)) return {};
  return bad("ERR_CAPABILITY", "principal lacks capability '" + cap + "'",
             "ternaryos-grant:" + cap);
}

bool Session::workspace_path(const std::string& path, fs::path& out, Result& r) {
  if (!opt_.jail.resolve(path, out)) {
    r = bad("ERR_PATH_JAIL", "path is outside the workspace root");
    return false;
  }
  const std::string rel = opt_.jail.relative_posix(out);
  PathJail self;
  self.roots.push_back(opt_.mcp ? opt_.jail.roots.front() / ".t81_ternaryos" : dir_);
  if (self.within(out) || !opt_.jail.writable(out)) {
    r = bad("ERR_PATH_JAIL", "session internals cannot be accessed as workspace files");
    return false;
  }
  const Verdict v = gov_.path(rel);
  if (v.trit != 1) {
    r = denied(v, "path " + rel);
    return false;
  }
  return true;
}

Result Session::do_run(const Entry& e, const std::string& label, std::string* receipt_ref,
                       const std::vector<std::string>& inputs) {
  if (e.kind != "program") {
    return bad("ERR_NOT_PROGRAM", label + " is " + e.kind + "; compile source first");
  }
  Bytes b;
  if (!load_bytes(e.ref, b)) return bad("ERR_OBJECT", "object is missing or corrupt");
  Payload p;
  Failure f;
  if (!decode_program(b, p, f)) return bad(f);
  p.params = e.params;
  if (!bind_inputs(p, inputs, f)) return bad(f);
  Execution x;
  if (!execute_host(p, gov_, budget(), x, f)) return bad(f);
  Obj body;
  body.str("plane", "host-t81vm")
      .str("program", label)
      .str("program_sha3_512", "sha3-512:" + p.digest)
      .str("policy_sha3_512", "sha3-512:" + gov_.digest)
      .str("principal", opt_.principal)
      .str("agent_id", opt_.agent_id)
      .num("tier", tier_)
      .num("budget", static_cast<std::int64_t>(budget()))
      .num("seq", static_cast<std::int64_t>(seq_))
      .raw("execution", x.json());
  if (!p.inputs.empty()) {
    body.raw("inputs", p.inputs).str("bound_program_sha3_512", "sha3-512:" + p.bound_digest);
  }
  const std::string receipt = make_receipt("hosted-run", body.done());
  const std::string rname = "receipt-" + std::to_string(seq_);
  Result stored = put_object(rname, "receipt", to_bytes(receipt));
  if (!stored.ok) return stored;
  const std::string rref = objects_[rname].ref;
  if (receipt_ref) *receipt_ref = rref;
  std::string msg;
  for (const auto& line : x.output) msg += line + "\n";
  msg += x.status + " r2=" + std::to_string(x.r2) + " steps=" + std::to_string(x.steps) +
         " receipt=" + rname;
  Result r =
      ok(msg,
         Obj().raw("execution", x.json()).str("receipt_ref", rref).raw("receipt", receipt).done());
  if (!x.ok) {
    r.ok = false;
    r.code = "ERR_VM_TRAP";
    r.trit = -1;
  }
  return r;
}

Result Session::exec(const std::vector<std::string>& w) {
  const std::string& c = w[0];
  const std::size_t n = w.size();
  auto usage = [&] { return bad("ERR_USAGE", std::string("usage: ") + find_spec(c)->usage); };
  auto missing = [&](const std::string& k) { return bad("ERR_NOT_FOUND", "no object " + k); };

  if (c == "help") {
    if (n > 2 || (n == 2 && w[1] != "operator")) return usage();
    std::vector<std::string> items;
    std::string text;
    for (const auto& s : kSpecs) {
      if (s.operator_help != (n == 2)) continue;
      items.push_back(spec_json(s));
      text += std::string(s.usage) + " -- " + s.summary + "\n";
    }
    if (n == 1) text += "help operator -- list TUI handoff commands";
    return ok(trim(text), Obj().raw("commands", json_array(items)).done());
  }
  if (c == "uname") {
    return ok("T81 TernaryOS governed hosted shell",
              Obj().str("system", "TernaryOS").str("plane", "host-t81vm").done());
  }
  if (c == "version") return ok(T81_VERSION_STR, Obj().str("version", T81_VERSION_STR).done());
  if (c == "whoami") return ok(opt_.principal + " " + opt_.agent_id, principal_json());
  if (c == "policy") {
    if (n != 1) {
      return bad("ERR_POLICY_IMMUTABLE", "the session policy cannot be changed",
                 "immutable_policy");
    }
    return ok(gov_.text, gov_.describe());
  }
  if (c == "studio" || c == "agent") {
    Result r = bad("ERR_HANDOFF_ONLY", "open the TUI separately with 't81 " + c + "'");
    r.data = Obj().str("handoff", "t81 " + c).done();
    return r;
  }
  if (c == "exit") {
    std::uint64_t code = 0;
    if (n > 2 || (n == 2 && (!parse_u64(w[1], code) || code > 255))) return usage();
    exited_ = true;
    exit_code_ = static_cast<int>(code);
    return ok("exit " + std::to_string(code),
              Obj().num("exit_code", static_cast<std::int64_t>(code)).done());
  }

  auto dir_of = [&](const std::string& d) -> std::optional<std::string> {
    if (d == "/" || d == "..") return std::string("/");
    if (d == ".") return cwd_;
    const std::string k = d.starts_with("/") ? d.substr(1) : d;
    for (const char* kind : kKinds) {
      if (k == kind) return "/" + k;
    }
    return std::nullopt;
  };
  if (c == "cd") {
    if (n > 2) return usage();
    auto d = dir_of(n == 2 ? w[1] : "/");
    if (!d) return bad("ERR_NOT_FOUND", "no directory " + w[1]);
    cwd_ = *d;
    return ok(cwd_, Obj().str("cwd", cwd_).done());
  }
  if (c == "ls" || c == "canonfs") {
    if (n > 2 || (c == "canonfs" && n == 2 && w[1] != "ls")) return usage();
    std::string d = c == "canonfs" ? "/" : cwd_;
    if (c == "ls" && n == 2) {
      auto t = dir_of(w[1]);
      if (!t) return bad("ERR_NOT_FOUND", "no directory " + w[1]);
      d = *t;
    }
    std::vector<std::string> items;
    std::string text;
    std::uint64_t total = 0;
    for (const auto& [name, e] : objects_) {
      if (d != "/" && "/" + e.kind != d) continue;
      items.push_back(entry_json(name, e));
      total += e.size;
      text += e.kind + " " + name + " " + e.ref + "\n";
    }
    Obj o;
    o.str("dir", d).raw("objects", json_array(items));
    if (c == "canonfs") {
      o.str("backend", "canonfs")
          .flag("persistent", !opt_.session_dir.empty())
          .num("bytes", static_cast<std::int64_t>(total));
    }
    return ok(text.empty() ? "(empty)" : trim(text), o.done());
  }
  if (c == "cat" || c == "hash") {
    if (n != 2) return usage();
    Entry e;
    std::string name;
    if (!resolve(w[1], e, name)) return missing(w[1]);
    Bytes b;
    if (!load_bytes(e.ref, b)) return bad("ERR_OBJECT", "object is missing or corrupt");
    if (c == "hash") {
      const std::string h = "sha3-512:" + sha_hex(b);
      return ok(h, Obj().str("ref", e.ref).str("sha3_512", h).done());
    }
    Obj o;
    o.raw("object", entry_json(name, e));
    if (e.kind == "program") {
      Payload p;
      Failure f;
      if (!decode_program(b, p, f)) return bad(f);
      o.num("instructions", static_cast<std::int64_t>(p.program.insns.size()));
      return ok(std::to_string(p.program.insns.size()) + " TISC instructions", o.done());
    }
    if (!is_text(b)) {
      o.flag("binary", true);
      return ok("binary object, " + std::to_string(b.size()) + " bytes", o.done());
    }
    o.str("text", to_text(b));
    return ok(to_text(b), o.done());
  }
  if (c == "put") {
    if (n < 3) return usage();
    std::string text = w[2];
    for (std::size_t i = 3; i < n; ++i) text += " " + w[i];
    return put_object(w[1], w[1].ends_with(".t81") ? "source" : "data", to_bytes(text));
  }
  if (c == "import") {
    if (n < 2 || n > 3) return usage();
    fs::path p;
    Result r;
    if (!workspace_path(w[1], p, r)) return r;
    Bytes b;
    if (!read_any(p, b, kMaxObject)) {
      return bad("ERR_IO", "could not read " + w[1] + " (limit 4 MiB)");
    }
    const std::string name = n == 3 ? w[2] : p.filename().string();
    std::string kind = "data";
    if (is_text(b)) {
      if (p.extension() == ".t81") kind = "source";
    } else {
      Payload prog;
      Failure f;
      if (decode_program(b, prog, f)) kind = "program";
    }
    return put_object(name, kind, b);
  }
  if (c == "export") {
    if (n != 3) return usage();
    Entry e;
    std::string name;
    if (!resolve(w[1], e, name)) return missing(w[1]);
    fs::path p;
    Result r;
    if (!workspace_path(w[2], p, r)) return r;
    std::error_code ec;
    if (fs::exists(p, ec)) return bad("ERR_EXISTS", "export does not overwrite existing files");
    std::string ext = p.extension().string();
    for (char& ch : ext) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
    if (ext == ".apl") {
      return bad("ERR_POLICY_IMMUTABLE", "export cannot create policy files", "immutable_policy");
    }
    Bytes b;
    if (!load_bytes(e.ref, b)) return bad("ERR_OBJECT", "object is missing or corrupt");
    if (!write_any(p, b)) return bad("ERR_IO", "could not write " + w[2]);
    const std::string rel = opt_.jail.relative_posix(p);
    return ok("exported " + rel, Obj().str("path", rel).str("ref", e.ref).done());
  }
  if (c == "rm") {
    if (n != 2) return usage();
    const auto it = objects_.find(w[1]);
    if (it == objects_.end()) return missing(w[1]);
    if (internal_kind(it->second.kind)) {
      std::error_code ec;
      fs::remove(dir_ / "internal" / it->second.ref.substr(4), ec);
      for (auto& [id, s] : services_) {
        if (s.last_receipt == it->second.ref) s.last_receipt.clear();
      }
    }
    objects_.erase(it);
    return ok("removed " + w[1], Obj().str("removed", w[1]).done());
  }
  if (c == "compile") {
    if (n < 2 || n > 3) return usage();
    Entry e;
    std::string name;
    if (!resolve(w[1], e, name)) return missing(w[1]);
    Bytes b;
    if (!load_bytes(e.ref, b)) return bad("ERR_OBJECT", "object is missing or corrupt");
    if (e.kind == "program" || !is_text(b)) {
      return bad("ERR_NOT_SOURCE", name + " is not T81Lang source");
    }
    Payload p;
    Failure f;
    if (!compile_source(to_text(b), name, p, f)) return bad(f);
    std::string out = n == 3 ? w[2] : name;
    if (n == 2) {
      if (out.ends_with(".t81")) out.resize(out.size() - 4);
      out += ".tisc";
    }
    Result r = put_object(out, "program", p.bytes);
    if (!r.ok) return r;
    objects_[out].params = p.params;
    r.data = Obj()
                 .raw("object", entry_json(out, objects_[out]))
                 .str("source_ref", e.ref)
                 .num("instructions", static_cast<std::int64_t>(p.program.insns.size()))
                 .str("program_sha3_512", "sha3-512:" + p.digest)
                 .done();
    return r;
  }
  if (c == "run") {
    if (n < 2) return usage();
    Entry e;
    std::string name;
    if (!resolve(w[1], e, name)) return missing(w[1]);
    return do_run(e, name, nullptr, std::vector<std::string>(w.begin() + 2, w.end()));
  }
  if (c == "tier") {
    if (n > 2) return usage();
    if (n == 2) {
      std::uint64_t t = 0;
      if (!parse_u64(w[1], t) || t < 1 || t > 5) return bad("ERR_USAGE", "tier must be 1-5");
      if (t > static_cast<std::uint64_t>(gov_.max_tier)) {
        return bad("ERR_TIER_LIMIT",
                   "policy limits the session tier to " + std::to_string(gov_.max_tier),
                   "ternaryos-max-tier");
      }
      if (static_cast<int>(t) > tier_) {
        if (Result r = need("elevate"); !r.ok) return r;
      }
      tier_ = static_cast<int>(t);
    }
    return ok("tier " + std::to_string(tier_) + " budget " + std::to_string(budget()),
              Obj()
                  .num("tier", tier_)
                  .num("max_tier", gov_.max_tier)
                  .num("instruction_budget", static_cast<std::int64_t>(budget()))
                  .done());
  }
  if (c == "service") {
    if (n < 2) return usage();
    const std::string& sub = w[1];
    auto sj = [&](const std::string& id, const Service& s) { return service_json(id, s); };
    if (sub == "list" && n == 2) {
      std::vector<std::string> items;
      std::string text;
      for (const auto& [id, s] : services_) {
        items.push_back(sj(id, s));
        text += id + " " + s.ref + "\n";
      }
      return ok(text.empty() ? "(none)" : trim(text),
                Obj().raw("services", json_array(items)).done());
    }
    if (sub == "define" && n == 4) {
      if (Result r = need("service"); !r.ok) return r;
      if (!valid_name(w[2])) return bad("ERR_NAME", "invalid service id");
      Entry e;
      std::string name;
      if (!resolve(w[3], e, name)) return missing(w[3]);
      if (e.kind != "program") return bad("ERR_NOT_PROGRAM", name + " is not a program");
      if (services_.size() >= 64 && !services_.count(w[2])) {
        return bad("ERR_STORE_FULL", "service limit reached");
      }
      services_[w[2]] = {e.ref, "", e.params};
      return ok("defined " + w[2], sj(w[2], services_[w[2]]));
    }
    if (n < 3 || (n > 3 && sub != "start")) return usage();
    auto it = services_.find(w[2]);
    if (it == services_.end()) return bad("ERR_NOT_FOUND", "no service " + w[2]);
    if (sub == "show") return ok(it->first + " " + it->second.ref, sj(it->first, it->second));
    if (sub == "remove") {
      if (Result r = need("service"); !r.ok) return r;
      services_.erase(it);
      return ok("removed " + w[2], Obj().str("removed", w[2]).done());
    }
    if (sub == "start") {
      if (Result r = need("service"); !r.ok) return r;
      if (Result r = need("run"); !r.ok) return r;
      std::string target = it->second.ref;
      for (const auto& [name, e] : objects_) {
        if (e.ref == it->second.ref && e.kind == "program") {
          target = name;
          break;
        }
      }
      for (const std::string& form : {"run " + target, "run " + it->second.ref}) {
        const Verdict v = gov_.command(form);
        if (v.trit != 1 && v.rule != "no-matching-allow-cmd") return denied(v, "command run");
      }
      std::string rref;
      Entry target_entry;
      target_entry.ref = it->second.ref;
      target_entry.kind = "program";
      target_entry.params = it->second.params;
      Result r = do_run(target_entry, "service:" + it->first, &rref,
                        std::vector<std::string>(w.begin() + 3, w.end()));
      if (!rref.empty()) it->second.last_receipt = rref;
      return r;
    }
    return usage();
  }
  if (c == "history") {
    std::string text;
    for (const auto& h : history_) text += h + "\n";
    return ok(text.empty() ? "(empty)" : trim(text),
              Obj().raw("history", json_strings(history_)).done());
  }
  if (c == "receipt") {
    if (n == 1) {
      std::vector<std::string> items;
      std::string text;
      for (const auto& [name, e] : objects_) {
        if (e.kind != "receipt") continue;
        items.push_back(entry_json(name, e));
        text += name + " " + e.ref + "\n";
      }
      return ok(text.empty() ? "(none)" : trim(text),
                Obj().raw("receipts", json_array(items)).done());
    }
    if (n != 2) return usage();
    Entry e;
    std::string name;
    if (!resolve(w[1], e, name) || e.kind != "receipt") return missing(w[1]);
    Bytes b;
    if (!load_bytes(e.ref, b)) return bad("ERR_OBJECT", "object is missing or corrupt");
    Failure f;
    if (!verify_receipt(to_text(b), f)) return bad(f);
    return ok("receipt digest verified",
              Obj().flag("verified", true).raw("receipt", to_text(b)).done());
  }
  if (c == "session") {
    if (n < 2) return usage();
    if (w[1] == "status" && n == 2) {
      return ok("cwd " + cwd_ + " tier " + std::to_string(tier_) + " objects " +
                    std::to_string(objects_.size()),
                Obj()
                    .flag("persistent", !opt_.session_dir.empty())
                    .raw("principal", principal_json())
                    .str("policy_sha3_512", "sha3-512:" + gov_.digest)
                    .num("commands_executed", static_cast<std::int64_t>(seq_))
                    .raw("state", snapshot_json())
                    .done());
    }
    if (w[1] == "checkpoint" && n == 2) {
      if (Result r = need("write"); !r.ok) return r;
      // The sequence number keeps each checkpoint's content distinct.
      std::string snap = snapshot_json();
      snap.insert(1, "\"seq\":" + std::to_string(seq_) + ",");
      return put_object("checkpoint-" + std::to_string(seq_), "checkpoint", to_bytes(snap));
    }
    if (w[1] == "diff" && n == 3) {
      Entry e;
      std::string name;
      if (!resolve(w[2], e, name)) return missing(w[2]);
      if (e.kind != "checkpoint") return bad("ERR_NOT_CHECKPOINT", name + " is not a checkpoint");
      Bytes b;
      JsonNode old;
      if (!load_bytes(e.ref, b) || !parse_json(to_text(b), old)) {
        return bad("ERR_OBJECT", "checkpoint is missing or corrupt");
      }
      std::vector<std::string> changes;
      if (mcp_detail::arg_str(old, "cwd") != cwd_) changes.push_back("cwd -> " + cwd_);
      std::uint64_t t = 0;
      mcp_detail::arg_u64(old, "tier", 0, t);
      if (t != static_cast<std::uint64_t>(tier_)) {
        changes.push_back("tier -> " + std::to_string(tier_));
      }
      std::map<std::string, std::string> before;
      if (const JsonNode* objs = field(old, "objects")) {
        for (const auto& o : objs->arr) {
          before[mcp_detail::arg_str(o, "name")] = mcp_detail::arg_str(o, "ref");
        }
      }
      for (const auto& [k, cur] : objects_) {
        if (cur.kind == "checkpoint") continue;
        const auto it = before.find(k);
        if (it == before.end()) {
          changes.push_back("added " + k);
        } else {
          if (it->second != cur.ref) changes.push_back("changed " + k);
          before.erase(it);
        }
      }
      for (const auto& [k, ref] : before) changes.push_back("removed " + k);
      JsonNode now;
      parse_json(snapshot_json(), now);
      const JsonNode* a = field(old, "services");
      const JsonNode* z = field(now, "services");
      if (!a || !z || a->raw != z->raw) changes.push_back("services changed");
      std::string text;
      for (const auto& ch : changes) text += ch + "\n";
      return ok(changes.empty() ? "equal" : trim(text),
                Obj().flag("equal", changes.empty()).raw("changes", json_strings(changes)).done());
    }
    return usage();
  }
  return bad("ERR_UNKNOWN_COMMAND", "unknown command " + c);
}

Batch Session::run() {
  Batch batch;
  std::vector<std::string> results;
  bool all_ok = true;
  std::size_t done = 0;
  std::size_t used = 0;
  std::string first_code;
  for (const auto& line : opt_.commands) {
    const std::string cmd = trim(line);
    if (cmd.empty() || cmd.starts_with("#")) continue;
    ++seq_;
    ++done;
    std::vector<std::string> words;
    Result r;
    if (used > kMaxBatchBytes) {
      r = bad("ERR_TOO_LARGE", "batch output exceeds 4 MiB");
    } else if (cmd.size() > kMaxCommandBytes) {
      r = bad("ERR_USAGE", "command is too long");
    } else if (!tokenize(cmd, words) || words.empty()) {
      r = bad("ERR_PARSE", "unmatched quote or empty command");
    } else if (const Spec* spec = find_spec(words[0]); spec == nullptr) {
      r = bad("ERR_UNKNOWN_COMMAND", "unknown command " + words[0] + "; run help");
    } else {
      std::string norm;
      for (const auto& word : words) norm += (norm.empty() ? "" : " ") + word;
      Verdict v = gov_.command(norm);
      if (v.trit == 1 && words.size() > 1 &&
          (words[0] == "run" || words[0] == "cat" || words[0] == "hash" || words[0] == "compile" ||
           words[0] == "export")) {
        Entry e;
        std::string name;
        if (resolve(words[1], e, name)) {
          for (const std::string& key : {name, e.ref}) {
            if (key == words[1]) continue;
            std::string form = words[0] + " " + key;
            for (std::size_t k = 2; k < words.size(); ++k) form += " " + words[k];
            const Verdict alt = gov_.command(form);
            if (alt.trit != 1 && alt.rule != "no-matching-allow-cmd") {
              v = alt;
              break;
            }
          }
        }
      }
      if (v.trit == 1 && words.size() > 2 && words[0] == "run") {
        // Inputs do not change which program a rule names.
        Entry e;
        std::string name;
        std::vector<std::string> keys = {words[1]};
        if (resolve(words[1], e, name)) {
          keys.push_back(name);
          keys.push_back(e.ref);
        }
        for (const auto& key : keys) {
          const Verdict alt = gov_.command("run " + key);
          if (alt.trit != 1 && alt.rule != "no-matching-allow-cmd") {
            v = alt;
            break;
          }
        }
      }
      if (v.trit == 1 && words.size() > 3 && words[0] == "service" && words[1] == "start") {
        const Verdict alt = gov_.command("service start " + words[2]);
        if (alt.trit != 1 && alt.rule != "no-matching-allow-cmd") v = alt;
      }
      // Help and exit stay reachable unless a rule names them explicitly.
      if ((words[0] == "help" || words[0] == "exit") && v.rule == "no-matching-allow-cmd") {
        v = {1, ""};
      }
      if (v.trit != 1) {
        r = denied(v, "command " + words[0]);
      } else if (r = need(spec->capability); r.ok) {
        try {
          r = exec(words);
        } catch (const std::exception& e) {
          r = bad("ERR_INTERNAL", e.what());
        }
        if (r.ok) r.rule = v.rule;
      }
    }
    history_.push_back(cmd.size() > 256 ? cmd.substr(0, 256) : cmd);
    if (history_.size() > kMaxHistory) history_.erase(history_.begin());
    Obj o;
    o.num("seq", static_cast<std::int64_t>(seq_))
        .str("command", cmd)
        .flag("ok", r.ok)
        .str("code", r.code)
        .num("trit", r.trit)
        .str("message", r.message);
    if (!r.rule.empty()) o.str("rule", r.rule);
    o.raw("data", r.data);
    results.push_back(o.done());
    used += results.back().size();
    batch.text += "> " + cmd + "\n" + (r.ok ? "" : r.code + ": ") + r.message + "\n";
    if (!r.ok && all_ok) first_code = r.code;
    if (!r.ok) all_ok = false;
    if (exited_ || (!r.ok && (!opt_.keep_going || used > kMaxBatchBytes))) break;
  }
  if (!opt_.session_dir.empty() && !write_any(dir_ / "session.json", to_bytes(state_json()))) {
    batch.json =
        failure_json("t81.ternaryos-shell.v1", {"ERR_SESSION_IO", "could not save session", ""});
    batch.text = "error: could not save session\n";
    return batch;
  }
  batch.ok = all_ok && exit_code_ == 0;
  batch.exit_code = exited_ && exit_code_ != 0 ? exit_code_ : (all_ok ? 0 : 1);
  Obj head;
  head.str("schema", "t81.ternaryos-shell.v1")
      .flag("ok", batch.ok)
      .num("exit_code", batch.exit_code);
  if (!batch.ok) head.str("code", first_code.empty() ? "ERR_EXIT" : first_code);
  batch.json = head.str("plane", "host-t81vm")
                   .flag("persistent", !opt_.session_dir.empty())
                   .raw("principal", principal_json())
                   .str("policy_sha3_512", "sha3-512:" + gov_.digest)
                   .num("executed", static_cast<std::int64_t>(done))
                   .raw("results", json_array(results))
                   .done();
  return batch;
}

// An operating-system file lock, released automatically if the process dies.
class Lock {
public:
  explicit Lock(const fs::path& p) {
    std::error_code ec;
    if (!fs::is_symlink(p, ec) && fs::is_directory(p, ec)) {
      fs::remove(p, ec);  // left by the earlier directory lock
    }
    if (fs::is_symlink(p, ec)) return;
#ifdef _WIN32
    handle_ =
        CreateFileW(p.c_str(), GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE,
                    nullptr, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (handle_ == INVALID_HANDLE_VALUE) return;
    OVERLAPPED ov{};
    held_ =
        LockFileEx(handle_, LOCKFILE_EXCLUSIVE_LOCK | LOCKFILE_FAIL_IMMEDIATELY, 0, 1, 0, &ov) != 0;
#else
    fd_ = ::open(p.c_str(), O_RDWR | O_CREAT | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (fd_ < 0) return;
    held_ = ::flock(fd_, LOCK_EX | LOCK_NB) == 0;
#endif
  }
  ~Lock() {
#ifdef _WIN32
    if (handle_ != INVALID_HANDLE_VALUE) CloseHandle(handle_);
#else
    if (fd_ >= 0) ::close(fd_);
#endif
  }
  Lock(const Lock&) = delete;
  Lock& operator=(const Lock&) = delete;
  bool held() const { return held_; }

private:
#ifdef _WIN32
  HANDLE handle_ = INVALID_HANDLE_VALUE;
#else
  int fd_ = -1;
#endif
  bool held_ = false;
};

}  // namespace

Batch run_session(const SessionOptions& options) {
  auto fail = [](const Failure& f) {
    Batch b;
    b.json = failure_json("t81.ternaryos-shell.v1", f);
    b.text = "error: " + f.code + ": " + f.message + "\n";
    return b;
  };
  if (options.commands.size() > kMaxCommands) {
    return fail({"ERR_USAGE", "at most 256 commands per batch", ""});
  }
  try {
    std::unique_ptr<Lock> lock;
    if (!options.session_dir.empty()) {
      fs::path dir;
      if (!options.jail.resolve(options.session_dir, dir)) {
        return fail({"ERR_PATH_JAIL", "session directory is outside the workspace root", ""});
      }
      std::error_code ec;
      fs::create_directories(dir, ec);
      lock = std::make_unique<Lock>(dir / ".lock");
      if (!lock->held()) return fail({"ERR_SESSION_BUSY", "session is in use", ""});
    }
    Session s(options);
    Failure f;
    if (!s.open(f)) return fail(f);
    return s.run();
  } catch (const std::exception& e) {
    return fail({"ERR_INTERNAL", e.what(), ""});
  }
}

bool session_policy(const fs::path& dir, std::string& out, Failure& err) {
  Bytes raw;
  JsonNode saved;
  std::error_code ec;
  if (fs::is_symlink(dir / "session.json", ec) || !read_any(dir / "session.json", raw) ||
      !parse_json(to_text(raw), saved) ||
      mcp_detail::arg_str(saved, "schema") != "t81.ternaryos-session.v1") {
    err = {"ERR_SESSION_INVALID", "no readable session at " + dir.string(), ""};
    return false;
  }
  out = mcp_detail::arg_str(saved, "policy");
  if (sha_hex(out) != mcp_detail::arg_str(saved, "policy_sha3_512")) {
    err = {"ERR_SESSION_INVALID", "stored session policy does not match its digest", ""};
    return false;
  }
  return true;
}

bool session_program(const fs::path& dir, const std::string& name, Payload& out, Failure& err) {
  auto fail = [&](std::string code, std::string msg) {
    err = {std::move(code), std::move(msg), ""};
    return false;
  };
  std::error_code ec;
  for (const char* child : {"session.json", "store"}) {
    if (fs::is_symlink(dir / child, ec)) {
      return fail("ERR_SESSION_IO", std::string(child) + " must not be a symlink");
    }
  }
  Bytes raw;
  JsonNode saved;
  if (!read_any(dir / "session.json", raw) || !parse_json(to_text(raw), saved) ||
      mcp_detail::arg_str(saved, "schema") != "t81.ternaryos-session.v1") {
    return fail("ERR_SESSION_INVALID", "no readable session at " + dir.string());
  }
  const JsonNode* objs = field(saved, "objects");
  if (objs == nullptr) return fail("ERR_SESSION_INVALID", "session has no objects");
  for (const auto& o : objs->arr) {
    const std::string ref = mcp_detail::arg_str(o, "ref");
    const std::string key = name.starts_with("@") ? name.substr(1) : name;
    if (mcp_detail::arg_str(o, "name") != key && ref != key) continue;
    if (mcp_detail::arg_str(o, "kind") != "program") {
      return fail("ERR_NOT_PROGRAM", name + " is not a compiled program");
    }
    t81::canonfs::CanonRef r;
    if (!parse_ref(ref, r)) return fail("ERR_SESSION_INVALID", "invalid object ref");
    try {
      auto store = t81::canonfs::make_persistent_driver(dir / "store");
      auto res = store->read_object_bytes(r);
      if (!res) return fail("ERR_OBJECT", "object is missing or corrupt");
      Bytes b;
      for (std::byte v : res.value()) b.push_back(std::to_integer<std::uint8_t>(v));
      if (!decode_program(b, out, err)) return false;
    } catch (const std::exception& e) {
      return fail("ERR_OBJECT", e.what());
    }
    out.params = params_from_json(field(o, "params"));
    return true;
  }
  return fail("ERR_NOT_FOUND", "no object " + name + " in session");
}

std::string command_catalog_json() {
  std::vector<std::string> items;
  for (const auto& s : kSpecs) items.push_back(spec_json(s));
  std::vector<std::string> guest(std::begin(kGuestOnly), std::end(kGuestOnly));
  std::vector<std::string> caps(std::begin(kCaps), std::end(kCaps));
  return Obj()
      .str("schema", "t81.ternaryos-commands.v1")
      .flag("ok", true)
      .raw("commands", json_array(items))
      .raw("guest_only", json_strings(guest))
      .raw("capabilities", json_strings(caps))
      .raw("agent_default_capabilities", json_strings({"read", "write", "run"}))
      .done();
}

std::string command_catalog_text() {
  std::string out;
  for (const auto& s : kSpecs) {
    out += std::string(s.usage) + "\n    " + s.summary + " [" + s.capability + "]\n";
  }
  out += "guest only:";
  for (const char* g : kGuestOnly) out += std::string(" ") + g;
  return out + "\n";
}

std::string mcp_tools_json() {
  return R"({"name":"t81.ternaryos_commands","description":"List TernaryOS shell commands and capabilities.","inputSchema":{"type":"object","properties":{"compact":{"type":"boolean"}}}},)"
         R"({"name":"t81.ternaryos_shell","description":"Run TernaryOS shell commands as an agent under the launcher's policy.","inputSchema":{"type":"object","required":["commands"],"properties":{"commands":{"type":"array","items":{"type":"string"}},"session":{"type":"string"},"keep_going":{"type":"boolean"},"compact":{"type":"boolean"}}}})";
}

bool mcp_call(const std::string& name, const JsonNode& args, const PathJail& jail,
              const std::string& policy_text, const std::string& agent_id, std::string& out) {
  if (name == "t81.ternaryos_commands") {
    out = command_catalog_json();
    return true;
  }
  if (name != "t81.ternaryos_shell") return false;
  auto fail = [&](const std::string& code, const std::string& msg) {
    out = failure_json("t81.ternaryos-shell.v1", {code, msg, ""});
    return true;
  };
  const JsonNode* cmds = field(args, "commands");
  if (!cmds || cmds->kind != JsonNode::Kind::Array || cmds->arr.empty()) {
    return fail("ERR_MISSING_ARG", "commands must be a non-empty array of strings");
  }
  SessionOptions o;
  o.jail = jail;
  o.principal = "agent";
  o.agent_id = agent_id;
  o.keep_going = mcp_detail::arg_bool(args, "keep_going", false);
  for (const auto& c : cmds->arr) {
    if (c.kind != JsonNode::Kind::String) return fail("ERR_USAGE", "commands must be strings");
    o.commands.push_back(c.str);
  }
  o.policy_text = policy_text;
  o.mcp = true;
  const std::string session = mcp_detail::arg_str(args, "session");
  if (!session.empty()) {
    if (!valid_name(session)) return fail("ERR_NAME", "session must be a simple name");
    const fs::path base = jail.roots.front() / ".t81_ternaryos";
    o.session_dir = base / session;
    std::error_code ec;
    if (!fs::exists(o.session_dir, ec)) {
      std::size_t count = 0;
      for (fs::directory_iterator it(base, ec), end; !ec && it != end; it.increment(ec)) {
        if (it->is_directory(ec)) ++count;
      }
      if (count >= kMaxMcpSessions) {
        return fail("ERR_STORE_FULL", "at most 32 TernaryOS sessions are allowed");
      }
    }
  }
  out = run_session(o).json;
  return true;
}

}  // namespace t81::cli::ternos
