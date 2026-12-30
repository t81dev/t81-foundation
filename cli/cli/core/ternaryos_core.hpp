#pragma once

// Shared engine for `t81 ternaryos`, `t81 enclave run`, and the opt-in MCP tools.

#include "cli/cli/core/mcp_internal/mcp_io_jail.hpp"
#include "cli/cli/core/mcp_internal/mcp_json.hpp"
#include "t81/axion/policy.hpp"
#include "t81/isa/program.hpp"

#include <cstdint>
#include <filesystem>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace t81::cli::ternos {

// Guest layout constants (must match runtime/kernel/axion/shell/tisc_subset.hpp).
inline constexpr std::uint32_t kGuestStackWords = 256u;
inline constexpr std::uint32_t kGuestMaxInsns = 1024u;
inline constexpr std::uint32_t kGuestInsnBytes = 20u;
inline constexpr std::uint32_t kGuestDirLba = 64u;
inline constexpr std::uint32_t kGuestMaxPrograms = 4u;
inline constexpr std::uint32_t kGuestEntryBytes = 96u;
inline constexpr std::uint32_t kGuestEntriesOffset = 128u;
inline constexpr std::uint32_t kGuestNameBytes = 24u;
inline constexpr std::uint32_t kGuestProgramSectors = 48u;
inline constexpr std::uint32_t kGuestScriptLba = 320u;
inline constexpr std::uint32_t kGuestScriptSectors = 16u;
inline constexpr std::uint32_t kGuestFlagAutorun = 1u;
inline constexpr std::uint32_t kGuestFlagScript = 2u;
inline constexpr std::uint32_t kGuestSymbolOffset = kGuestMaxInsns * kGuestInsnBytes;

inline std::uint64_t guest_tier_budget(std::uint64_t max_steps, std::uint32_t tier,
                                       std::uint32_t max_tier) noexcept {
  if (max_tier == 0) return max_steps;
  const std::uint64_t b = max_steps * tier / max_tier;
  return b == 0 ? 1 : b;
}

namespace fs = std::filesystem;
using Bytes = std::vector<std::uint8_t>;
using mcp_detail::JsonNode;
using mcp_detail::PathJail;

struct Failure {
  std::string code;
  std::string message;
  std::string rule;
};

std::string hex_of(const std::uint8_t* data, std::size_t n);
std::string sha_hex(const Bytes& bytes);
std::string sha_hex(std::string_view text);
Bytes to_bytes(std::string_view text);
std::string to_text(const Bytes& bytes);
bool is_text(const Bytes& bytes);
std::string q(std::string_view text);
std::string json_strings(const std::vector<std::string>& items);
std::string json_array(const std::vector<std::string>& raw_items);
std::string trim(std::string_view text);
std::vector<std::string> split_lines(std::string_view text);
bool parse_u64(std::string_view text, std::uint64_t& out);
bool valid_name(std::string_view name);

class Obj {
public:
  Obj& raw(std::string_view key, std::string_view value);
  Obj& str(std::string_view key, std::string_view value);
  Obj& num(std::string_view key, std::int64_t value);
  Obj& flag(std::string_view key, bool value);
  std::string done() const { return "{" + body_ + "}"; }

private:
  std::string body_;
};

const JsonNode* field(const JsonNode& node, const std::string& key);
bool parse_json(std::string_view text, JsonNode& out);

bool read_any(const fs::path& path, Bytes& out, std::uint64_t limit = 64ull << 20);
bool write_any(const fs::path& path, const Bytes& data);

class TempDir {
public:
  TempDir();
  ~TempDir();
  TempDir(const TempDir&) = delete;
  TempDir& operator=(const TempDir&) = delete;
  const fs::path& path() const { return path_; }

private:
  fs::path path_;
};

// ── Policy ───────────────────────────────────────────────────────────────────

struct Verdict {
  int trit = 1;
  std::string rule;
};

struct Governance {
  std::string text;
  std::string digest;  // raw hex
  t81::axion::Policy policy;
  std::map<std::string, std::vector<std::string>> rules;
  std::string mode = "fail-closed";
  std::string crypto_epoch;
  std::uint64_t max_steps = 100000;
  std::uint32_t max_stack = kGuestStackWords;
  int max_tier = 5;
  std::vector<std::pair<std::string, std::string>> vm_clauses;

  bool has(const std::string& key) const { return rules.count(key) != 0; }
  std::vector<std::string> get(const std::string& key) const;
  Verdict command(std::string_view cmd) const;
  Verdict path(std::string_view rel) const;
  bool program_pinned(const std::string& digest_hex) const;
  bool denies(const std::string& capability) const;
  std::string vm_policy(std::uint64_t steps, const std::string& extra) const;
  std::string describe() const;
};

std::string default_policy_text();
bool load_governance(const std::string& text, Governance& out, Failure& err);

// ── Programs ─────────────────────────────────────────────────────────────────

struct Param {
  std::string name;
  std::string type;
};

struct Payload {
  t81::tisc::Program program;
  Bytes bytes;
  std::string digest;         // raw hex of bytes
  std::string kind;           // tisc | t81lang
  std::vector<Param> params;  // declared main parameters, known for T81Lang source
  std::string inputs;         // JSON array of bound inputs, empty when none
  std::string bound_digest;   // raw hex of the program with inputs bound
};

std::string params_json(const std::vector<Param>& params);
std::vector<Param> params_from_json(const JsonNode* node);
// Binds arguments to main's parameters. The original digest is kept for pinning.
bool bind_inputs(Payload& payload, const std::vector<std::string>& args, Failure& err);
// Structured form of an ERR_COMPILE message.
std::string compile_diagnostics_json(const std::string& message);

bool compile_source(const std::string& source, const std::string& name, Payload& out, Failure& err);
bool decode_program(const Bytes& bytes, Payload& out, Failure& err);
bool load_payload_bytes(const Bytes& bytes, const std::string& name, Payload& out, Failure& err);
bool read_canon_ref(const fs::path& root, const std::string& ref, Bytes& out, Failure& err);

struct Execution {
  bool ok = false;
  std::string status;
  std::uint64_t steps = 0;
  std::int64_t r2 = 0;
  std::vector<std::string> output;
  std::string digest;
  std::string detail;
  std::string json() const;
};

bool execute_host(const Payload& payload, const Governance& gov, std::uint64_t steps,
                  Execution& out, Failure& err);

struct GuestProgram {
  std::string name;
  std::uint32_t instructions = 0;
  Bytes code;  // encoded subset instructions (instructions * 20 bytes)
  Bytes symbols;  // encoded string literal table
  std::string digest;
  Execution expected;
  std::string inputs;  // JSON array of bound inputs, empty when none
};

// Runs a prepared program in the subset interpreter on the host.
bool evaluate_guest_program(const GuestProgram& program, std::uint64_t steps,
                            std::uint32_t max_stack, Execution& out, Failure& err);
bool prepare_guest_program(const Payload& payload, const Governance& gov, const Execution& host,
                           const std::string& name, GuestProgram& out, Failure& err);

// ── Guest ────────────────────────────────────────────────────────────────────

struct GuestConfig {
  fs::path efi;
  fs::path qemu;
  fs::path firmware;
  fs::path firmware_vars;
  int timeout_s = 60;
};

fs::path default_efi_path(const fs::path& build_dir);
bool resolve_guest_config(GuestConfig& cfg, Failure& err);
bool build_boot_image(const Bytes& efi, Bytes& image, Failure& err);
Bytes build_store_image(const Governance& gov, const std::vector<GuestProgram>& programs,
                        std::uint32_t flags, const std::string& script, const Bytes& base = {});
std::vector<std::string> qemu_argv(const GuestConfig& cfg, const std::string& vars,
                                   const std::string& boot, const std::string& store);

struct GuestRun {
  bool booted = false;
  bool timed_out = false;
  bool powered_off = false;
  int exit_code = -1;
  std::string log;
  std::string efi_digest;
  std::string store_digest;
  std::vector<std::string> outputs;  // one per scripted command
  std::vector<Execution> results;
  std::vector<std::string> result_names;
  std::vector<std::string> result_digests;
  std::vector<std::size_t> result_commands;  // index into outputs
  std::string policy_digest;
  bool script_done = false;
};

bool run_guest(const GuestConfig& cfg, const Bytes& store, GuestRun& out, Failure& err);
bool same_result(const Execution& a, const Execution& b);
std::string guest_command_status(const std::string& output);

// ── Receipts ─────────────────────────────────────────────────────────────────

std::string make_receipt(const std::string& kind, const std::string& body_json);
bool verify_receipt(const std::string& text, Failure& err);

// ── Hosted session ───────────────────────────────────────────────────────────

struct SessionOptions {
  PathJail jail;
  fs::path session_dir;  // empty: ephemeral
  std::optional<std::string> policy_text;
  std::string principal = "agent";
  std::string agent_id = "agent";
  bool keep_going = false;
  bool mcp = false;  // hide every .t81_ternaryos session from workspace access
  std::vector<std::string> commands;
};

struct Batch {
  bool ok = false;
  int exit_code = 1;
  std::string json;
  std::string text;
};

Batch run_session(const SessionOptions& options);
// Reads a stored program from a persistent session.
bool session_policy(const fs::path& dir, std::string& out, Failure& err);
bool session_program(const fs::path& dir, const std::string& name, Payload& out, Failure& err);
std::string command_catalog_json();
std::string command_catalog_text();
std::string failure_json(const std::string& schema, const Failure& err);

// Opt-in MCP surface.
std::string mcp_tools_json();
bool mcp_call(const std::string& name, const JsonNode& args, const PathJail& jail,
              const std::string& policy_text, const std::string& agent_id, std::string& out);

}  // namespace t81::cli::ternos
