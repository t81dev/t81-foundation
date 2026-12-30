#include "cli/cli/core/cmd_receipt_elevation.hpp"

#include "cli/cli/core/mcp_internal/mcp_json.hpp"
#include "cli/cli/core/mcp_internal/mcp_policy_eval.hpp"
#include "crypto/ed25519_bundle.hpp"
#include "t81/canonfs/canon_driver.hpp"
#include "t81/crypto/sha3.hpp"

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <optional>
#include <span>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>

namespace t81::cli {

namespace {

namespace fs = std::filesystem;
using namespace t81::cli::mcp_detail;

bool parse_hex64_ref(const std::string& hex, t81::canonfs::CanonRef& out_ref) {
  if (hex.size() != 64) return false;
  auto nib = [](char c) -> int {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return 10 + (c - 'a');
    if (c >= 'A' && c <= 'F') return 10 + (c - 'A');
    return -1;
  };
  for (size_t i = 0; i < 32; ++i) {
    const int hi = nib(hex[2 * i]);
    const int lo = nib(hex[2 * i + 1]);
    if (hi < 0 || lo < 0) return false;
    out_ref.hash.h.bytes[i] = static_cast<uint8_t>((hi << 4) | lo);
  }
  return true;
}

std::string canonref_to_hex(const t81::canonfs::CanonRef& ref) {
  std::ostringstream oss;
  oss << std::hex << std::setfill('0');
  for (uint8_t b : ref.hash.h.bytes) {
    oss << std::setw(2) << static_cast<unsigned>(b);
  }
  return oss.str();
}

bool read_plain_file(const fs::path& p, std::vector<uint8_t>& out) {
  std::ifstream ifs(p, std::ios::binary);
  if (!ifs) return false;
  out.assign(std::istreambuf_iterator<char>(ifs), std::istreambuf_iterator<char>());
  return !ifs.bad();
}

bool scope_glob_is_safe(const std::string& glob) {
  if (glob.empty() || glob.size() > 512) return false;
  if (glob.front() == '/' || glob.front() == '\\') return false;
  if (glob.find("..") != std::string::npos) return false;
  if (glob.find('\0') != std::string::npos) return false;
  // ImmutablePolicyRootScope: scope must never match axion_root.apl.
  if (glob_match_path(glob, "axion_root.apl")) return false;
  return true;
}

bool load_or_generate_keypair(const fs::path& key_path, t81::crypto::Ed25519KeyPair& out_kp,
                              std::string& err_out) {
  if (key_path.empty()) {
    out_kp = t81::crypto::ed25519_generate_keypair();
    return true;
  }
  std::ifstream kfs(key_path);
  if (!kfs) {
    err_out = "could not open --key file";
    return false;
  }
  std::ostringstream ss;
  ss << kfs.rdbuf();
  auto seed_opt = t81::crypto::import_private_key_pem(ss.str());
  if (!seed_opt.has_value()) {
    err_out = "failed to parse Ed25519 private key PEM";
    return false;
  }
  out_kp = t81::crypto::ed25519_keypair_from_seed(*seed_opt);
  return true;
}

int emit_err(bool json_out, const std::string& schema, const std::string& code,
             const std::string& msg) {
  if (json_out) {
    std::cout << "{\"schema\":\"" << schema << "\",\"ok\":false,\"trit\":-1,\"verdict\":\"Deny\","
              << "\"code\":\"" << json_escape_mcp(code) << "\",\"error\":\"" << json_escape_mcp(msg)
              << "\"}\n";
  } else {
    std::cerr << "Error [" << code << "]: " << msg << "\n";
  }
  return 1;
}

bool verify_sealed_object(const std::string& raw, JsonNode& root_out, JsonNode& payload_out) {
  ScopedJsonParser parser(raw);
  if (!parser.parse(root_out) || root_out.kind != JsonNode::Kind::Object) return false;
  const auto pay_it = root_out.obj.find("payload");
  if (pay_it == root_out.obj.end() || pay_it->second.kind != JsonNode::Kind::Object) return false;
  const std::string sig_b64 = arg_str(root_out, "ed25519_signature_b64");
  const std::string pub_pem = arg_str(root_out, "public_key_pem");
  if (sig_b64.empty() || pub_pem.empty()) return false;
  auto pub_opt = t81::crypto::import_public_key_pem(pub_pem);
  if (!pub_opt.has_value()) return false;
  if (!t81::crypto::verify_rfc00d4_payload_b64(*pub_opt, pay_it->second.raw, sig_b64)) return false;
  payload_out = pay_it->second;
  return true;
}

int handle_grant_elevation(const Args& args) {
  const std::string schema = "t81.capability-elevation.v1";
  fs::path ledger_dir = ".t81_receipt_ledger";
  fs::path policy_path = args.policy.value_or(fs::path{});
  fs::path key_path;
  std::string agent_id;
  std::string approver_id = "operator";
  std::string scope_glob;
  std::string expires_utc;
  std::string reason_text = "operator-approved bounded capability elevation";
  std::vector<std::string> supporting_refs;
  int64_t max_uses = 1;
  bool json_out = false;

  for (size_t i = 1; i < args.command_args.size(); ++i) {
    const std::string& tok = args.command_args[i];
    if (tok == "--agent-id" && i + 1 < args.command_args.size()) {
      agent_id = args.command_args[++i];
    } else if (tok == "--scope-glob" && i + 1 < args.command_args.size()) {
      scope_glob = args.command_args[++i];
    } else if (tok == "--policy" && i + 1 < args.command_args.size()) {
      policy_path = args.command_args[++i];
    } else if (tok == "--ledger" && i + 1 < args.command_args.size()) {
      ledger_dir = args.command_args[++i];
    } else if (tok == "--key" && i + 1 < args.command_args.size()) {
      key_path = args.command_args[++i];
    } else if (tok == "--approver" && i + 1 < args.command_args.size()) {
      approver_id = args.command_args[++i];
    } else if (tok == "--max-uses" && i + 1 < args.command_args.size()) {
      try {
        max_uses = std::stoll(args.command_args[++i]);
      } catch (...) {
        return emit_err(true, schema, "ERR_INVALID_ARG", "--max-uses must be a positive integer");
      }
    } else if (tok == "--expires-utc" && i + 1 < args.command_args.size()) {
      expires_utc = args.command_args[++i];
    } else if (tok == "--supporting-ref" && i + 1 < args.command_args.size()) {
      supporting_refs.push_back(args.command_args[++i]);
    } else if (tok == "--reason" && i + 1 < args.command_args.size()) {
      reason_text = args.command_args[++i];
    } else if (tok == "--require-distinct-approver") {
      // Enforced unconditionally per RFC-00D9 NoSelfMintedElevation.
    } else if (tok == "--json") {
      json_out = true;
    }
  }

  if (agent_id.empty()) {
    return emit_err(json_out, schema, "ERR_MISSING_ARG", "--agent-id is required");
  }
  if (policy_path.empty()) {
    return emit_err(json_out, schema, "ERR_MISSING_ARG", "--policy <axion_root.apl> is required");
  }
  if (approver_id.empty() || approver_id == agent_id) {
    return emit_err(json_out, schema, "ERR_SELF_MINT_DENIED",
                    "RFC-00D9 NoSelfMintedElevation: approver must be distinct from agent_id");
  }
  if (!scope_glob_is_safe(scope_glob)) {
    return emit_err(json_out, schema, "ERR_UNSAFE_SCOPE_GLOB",
                    "scope_glob must be relative, bounded, and never match axion_root.apl");
  }
  if (max_uses < 1 || max_uses > 10000) {
    return emit_err(json_out, schema, "ERR_INVALID_ARG", "--max-uses must be in [1, 10000]");
  }

  std::vector<uint8_t> policy_bytes;
  if (!read_plain_file(policy_path, policy_bytes)) {
    return emit_err(json_out, schema, "ERR_POLICY_IO", "could not read --policy file");
  }
  const std::string parent_policy_sha = sha3_512_hex(policy_bytes);

  t81::crypto::Ed25519KeyPair kp{};
  std::string key_err;
  if (!load_or_generate_keypair(key_path, kp, key_err)) {
    return emit_err(json_out, schema, "ERR_KEY_LOAD_FAILED", key_err);
  }

  std::string sup_json = "[";
  for (size_t i = 0; i < supporting_refs.size(); ++i) {
    if (i > 0) sup_json += ",";
    sup_json += "\"" + json_escape_mcp(supporting_refs[i]) + "\"";
  }
  sup_json += "]";

  const std::string meaning_json = "{\"action\":\"capability_elevation_grant\",\"agent_id\":\"" +
                                   json_escape_mcp(agent_id) + "\",\"scope_glob\":\"" +
                                   json_escape_mcp(scope_glob) + "\"}";
  const std::string evidence_json =
      "{\"expires_utc\":\"" + json_escape_mcp(expires_utc) +
      "\",\"max_uses\":" + std::to_string(max_uses) + ",\"parent_policy_sha3_512\":\"" +
      json_escape_mcp(parent_policy_sha) + "\",\"reason\":\"" + json_escape_mcp(reason_text) +
      "\",\"supporting_receipt_refs\":" + sup_json + "}";
  const std::string authority_json = "{\"approver_id\":\"" + json_escape_mcp(approver_id) +
                                     "\",\"distinct_approver\":true,\"verdict\":\"Allow\"}";

  const std::string payload =
      t81::crypto::rfc00d4_canonical_signing_payload(meaning_json, evidence_json, authority_json);
  const std::string sig_b64 =
      t81::crypto::sign_rfc00d4_payload_b64(kp.seed, kp.public_key, payload);
  const std::string pub_pem = t81::crypto::export_public_key_pem(kp.public_key);
  const std::string sealed = "{\"schema\":\"" + schema + "\",\"payload\":" + payload +
                             ",\"ed25519_signature_b64\":\"" + sig_b64 +
                             "\",\"public_key_pem\":\"" + json_escape_mcp(pub_pem) + "\"}";

  std::error_code ec;
  fs::create_directories(ledger_dir, ec);
  auto drv = t81::canonfs::make_persistent_driver(ledger_dir);
  if (!drv) {
    return emit_err(json_out, schema, "ERR_LEDGER_OPEN", "could not open CanonFS receipt ledger");
  }
  std::vector<std::byte> raw_bytes(sealed.size());
  for (size_t i = 0; i < sealed.size(); ++i) {
    raw_bytes[i] = static_cast<std::byte>(static_cast<unsigned char>(sealed[i]));
  }
  auto wres = drv->write_object(t81::canonfs::ObjectType::RawBlock, raw_bytes);
  if (!wres.has_value()) {
    return emit_err(json_out, schema, "ERR_LEDGER_WRITE", "failed to write grant to CanonFS");
  }
  const std::string grant_ref = canonref_to_hex(wres.value());

  if (json_out) {
    std::cout << "{\"schema\":\"" << schema << "\",\"ok\":true,\"trit\":1,\"verdict\":\"Allow\","
              << "\"grant_canonfs_ref\":\"" << grant_ref << "\",\"agent_id\":\""
              << json_escape_mcp(agent_id) << "\",\"approver_id\":\""
              << json_escape_mcp(approver_id) << "\",\"scope_glob\":\""
              << json_escape_mcp(scope_glob) << "\",\"max_uses\":" << max_uses
              << ",\"expires_utc\":\"" << json_escape_mcp(expires_utc)
              << "\",\"parent_policy_sha3_512\":\"" << json_escape_mcp(parent_policy_sha)
              << "\",\"ed25519_signature_b64\":\"" << sig_b64 << "\"}\n";
  } else {
    std::cout << "Granted capability elevation: " << grant_ref << " (agent=" << agent_id
              << ", scope=" << scope_glob << ", approver=" << approver_id << ")\n";
  }
  return 0;
}

int handle_revoke_elevation(const Args& args) {
  const std::string schema = "t81.capability-revocation.v1";
  fs::path ledger_dir = ".t81_receipt_ledger";
  fs::path key_path;
  std::string grant_ref_hex;
  std::string approver_id = "operator";
  std::string reason_text = "operator-revoked capability elevation";
  bool json_out = false;

  for (size_t i = 1; i < args.command_args.size(); ++i) {
    const std::string& tok = args.command_args[i];
    if (tok == "--grant-ref" && i + 1 < args.command_args.size()) {
      grant_ref_hex = args.command_args[++i];
    } else if (tok == "--ledger" && i + 1 < args.command_args.size()) {
      ledger_dir = args.command_args[++i];
    } else if (tok == "--key" && i + 1 < args.command_args.size()) {
      key_path = args.command_args[++i];
    } else if (tok == "--approver" && i + 1 < args.command_args.size()) {
      approver_id = args.command_args[++i];
    } else if (tok == "--reason" && i + 1 < args.command_args.size()) {
      reason_text = args.command_args[++i];
    } else if (tok == "--json") {
      json_out = true;
    }
  }

  t81::canonfs::CanonRef grant_ref{};
  if (!parse_hex64_ref(grant_ref_hex, grant_ref)) {
    return emit_err(json_out, schema, "ERR_INVALID_GRANT_REF",
                    "--grant-ref must be a 64-char hex CanonFS reference");
  }
  auto drv = t81::canonfs::make_persistent_driver(ledger_dir);
  if (!drv) {
    return emit_err(json_out, schema, "ERR_LEDGER_OPEN", "could not open CanonFS receipt ledger");
  }
  auto existing = drv->read_object_bytes(grant_ref);
  if (!existing.has_value()) {
    return emit_err(json_out, schema, "ERR_GRANT_NOT_FOUND",
                    "target grant_ref not found in CanonFS ledger");
  }

  t81::crypto::Ed25519KeyPair kp{};
  std::string key_err;
  if (!load_or_generate_keypair(key_path, kp, key_err)) {
    return emit_err(json_out, schema, "ERR_KEY_LOAD_FAILED", key_err);
  }

  const std::string meaning_json =
      "{\"action\":\"capability_elevation_revoke\",\"grant_canonfs_ref\":\"" + grant_ref_hex +
      "\"}";
  const std::string evidence_json = "{\"grant_canonfs_ref\":\"" + grant_ref_hex +
                                    "\",\"reason\":\"" + json_escape_mcp(reason_text) + "\"}";
  const std::string authority_json =
      "{\"approver_id\":\"" + json_escape_mcp(approver_id) + "\",\"verdict\":\"Revoked\"}";

  const std::string payload =
      t81::crypto::rfc00d4_canonical_signing_payload(meaning_json, evidence_json, authority_json);
  const std::string sig_b64 =
      t81::crypto::sign_rfc00d4_payload_b64(kp.seed, kp.public_key, payload);
  const std::string pub_pem = t81::crypto::export_public_key_pem(kp.public_key);
  const std::string sealed = "{\"schema\":\"" + schema + "\",\"payload\":" + payload +
                             ",\"ed25519_signature_b64\":\"" + sig_b64 +
                             "\",\"public_key_pem\":\"" + json_escape_mcp(pub_pem) + "\"}";

  std::vector<std::byte> raw_bytes(sealed.size());
  for (size_t i = 0; i < sealed.size(); ++i) {
    raw_bytes[i] = static_cast<std::byte>(static_cast<unsigned char>(sealed[i]));
  }
  auto wres = drv->write_object(t81::canonfs::ObjectType::RawBlock, raw_bytes);
  if (!wres.has_value()) {
    return emit_err(json_out, schema, "ERR_LEDGER_WRITE", "failed to write revocation to CanonFS");
  }
  const std::string rev_ref = canonref_to_hex(wres.value());

  if (json_out) {
    std::cout << "{\"schema\":\"" << schema << "\",\"ok\":true,\"trit\":-1,\"verdict\":\"Revoked\","
              << "\"grant_canonfs_ref\":\"" << grant_ref_hex << "\",\"revocation_canonfs_ref\":\""
              << rev_ref << "\",\"approver_id\":\"" << json_escape_mcp(approver_id)
              << "\",\"ed25519_signature_b64\":\"" << sig_b64 << "\"}\n";
  } else {
    std::cout << "Revoked capability elevation " << grant_ref_hex << " -> " << rev_ref << "\n";
  }
  return 0;
}

int handle_verify_elevation(const Args& args) {
  const std::string schema = "t81.capability-elevation-verify.v1";
  fs::path ledger_dir = ".t81_receipt_ledger";
  fs::path policy_path = args.policy.value_or(fs::path{});
  std::string grant_ref_hex;
  std::string now_utc;
  bool json_out = false;

  for (size_t i = 1; i < args.command_args.size(); ++i) {
    const std::string& tok = args.command_args[i];
    if (tok == "--grant-ref" && i + 1 < args.command_args.size()) {
      grant_ref_hex = args.command_args[++i];
    } else if (tok == "--policy" && i + 1 < args.command_args.size()) {
      policy_path = args.command_args[++i];
    } else if (tok == "--ledger" && i + 1 < args.command_args.size()) {
      ledger_dir = args.command_args[++i];
    } else if (tok == "--now-utc" && i + 1 < args.command_args.size()) {
      now_utc = args.command_args[++i];
    } else if (tok == "--json") {
      json_out = true;
    }
  }

  t81::canonfs::CanonRef grant_ref{};
  if (!parse_hex64_ref(grant_ref_hex, grant_ref)) {
    return emit_err(json_out, schema, "ERR_INVALID_GRANT_REF",
                    "--grant-ref must be a 64-char hex CanonFS reference");
  }
  if (policy_path.empty()) {
    return emit_err(json_out, schema, "ERR_MISSING_ARG", "--policy <axion_root.apl> is required");
  }
  std::vector<uint8_t> policy_bytes;
  if (!read_plain_file(policy_path, policy_bytes)) {
    return emit_err(json_out, schema, "ERR_POLICY_IO", "could not read --policy file");
  }
  const std::string active_policy_sha = sha3_512_hex(policy_bytes);
  const ElevationVerifyResult vres =
      verify_elevation_grant_in_ledger(ledger_dir, grant_ref_hex, active_policy_sha, "", now_utc);
  if (!vres.valid) {
    return emit_err(json_out, schema, vres.code, vres.error);
  }

  if (json_out) {
    std::cout << "{\"schema\":\"" << schema << "\",\"ok\":true,\"trit\":1,\"verdict\":\"Allow\","
              << "\"grant_canonfs_ref\":\"" << grant_ref_hex << "\",\"agent_id\":\""
              << json_escape_mcp(vres.agent_id) << "\",\"approver_id\":\""
              << json_escape_mcp(vres.approver_id) << "\",\"scope_glob\":\""
              << json_escape_mcp(vres.scope_glob) << "\",\"parent_policy_sha3_512\":\""
              << json_escape_mcp(vres.parent_policy_sha3_512)
              << "\",\"uses_consumed\":" << vres.uses_consumed << ",\"max_uses\":" << vres.max_uses
              << ",\"revoked\":false}\n";
  } else {
    std::cout << "Elevation grant VALID: " << grant_ref_hex << " (agent=" << vres.agent_id
              << ", scope=" << vres.scope_glob << ")\n";
  }
  return 0;
}

}  // namespace

ElevationVerifyResult verify_elevation_grant_in_ledger(const std::filesystem::path& ledger_dir,
                                                       const std::string& grant_ref_hex,
                                                       const std::string& active_policy_sha3_512,
                                                       const std::string& expected_agent_id,
                                                       const std::string& now_utc) {
  ElevationVerifyResult out;
  t81::canonfs::CanonRef grant_ref{};
  if (!parse_hex64_ref(grant_ref_hex, grant_ref)) {
    out.code = "ERR_INVALID_GRANT_REF";
    out.error = "--grant-ref must be a 64-char hex CanonFS reference";
    return out;
  }
  auto drv = t81::canonfs::make_persistent_driver(ledger_dir);
  if (!drv) {
    out.code = "ERR_LEDGER_OPEN";
    out.error = "could not open CanonFS receipt ledger";
    return out;
  }
  auto obj_res = drv->read_object_bytes(grant_ref);
  if (!obj_res.has_value()) {
    out.code = "ERR_GRANT_NOT_FOUND";
    out.error = "grant object not found in ledger";
    return out;
  }
  const std::string raw(reinterpret_cast<const char*>(obj_res.value().data()),
                        obj_res.value().size());

  JsonNode root, payload;
  if (!verify_sealed_object(raw, root, payload)) {
    out.code = "ERR_ELEVATION_BAD_SIGNATURE";
    out.error = "grant Ed25519 signature or payload verification failed";
    return out;
  }
  if (arg_str(root, "schema") != "t81.capability-elevation.v1") {
    out.code = "ERR_ELEVATION_WRONG_SCHEMA";
    out.error = "referenced object is not a t81.capability-elevation.v1 grant";
    return out;
  }
  const auto m_it = payload.obj.find("meaning");
  const auto e_it = payload.obj.find("evidence");
  const auto a_it = payload.obj.find("authority");
  if (m_it == payload.obj.end() || e_it == payload.obj.end() || a_it == payload.obj.end()) {
    out.code = "ERR_ELEVATION_MALFORMED";
    out.error = "grant payload missing sections";
    return out;
  }
  out.agent_id = arg_str(m_it->second, "agent_id");
  out.scope_glob = arg_str(m_it->second, "scope_glob");
  out.approver_id = arg_str(a_it->second, "approver_id");
  out.parent_policy_sha3_512 = arg_str(e_it->second, "parent_policy_sha3_512");
  const std::string expires_utc = arg_str(e_it->second, "expires_utc");
  if (!arg_int64_strict(e_it->second, "max_uses", out.max_uses, 1) || out.max_uses < 1) {
    out.code = "ERR_ELEVATION_MALFORMED";
    out.error = "grant payload has invalid max_uses";
    return out;
  }

  if (out.agent_id.empty() || out.approver_id.empty() || out.agent_id == out.approver_id) {
    out.code = "ERR_SELF_MINT_DENIED";
    out.error = "grant violates NoSelfMintedElevation";
    return out;
  }
  if (!expected_agent_id.empty() && out.agent_id != expected_agent_id) {
    out.code = "ERR_ELEVATION_AGENT_MISMATCH";
    out.error = "grant agent_id does not match requesting agent_id";
    return out;
  }
  if (!scope_glob_is_safe(out.scope_glob)) {
    out.code = "ERR_UNSAFE_SCOPE_GLOB";
    out.error = "grant violates ImmutablePolicyRootScope";
    return out;
  }
  if (out.parent_policy_sha3_512 != active_policy_sha3_512) {
    out.code = "ERR_ELEVATION_POLICY_DRIFT";
    out.error = "axion_root.apl hash changed since grant issuance";
    return out;
  }
  if (!expires_utc.empty() && !now_utc.empty() && now_utc > expires_utc) {
    out.code = "ERR_ELEVATION_EXPIRED";
    out.error = "grant expires_utc has elapsed";
    return out;
  }

  const fs::path objs_dir = ledger_dir / "objects";
  std::error_code ec;
  if (fs::exists(objs_dir, ec)) {
    for (const auto& entry : fs::recursive_directory_iterator(objs_dir, ec)) {
      if (!entry.is_regular_file(ec)) continue;
      std::vector<uint8_t> obytes;
      if (!read_plain_file(entry.path(), obytes)) continue;
      const std::string oraw(obytes.begin(), obytes.end());
      if (oraw.find(grant_ref_hex) == std::string::npos) continue;
      if (oraw.find("t81.capability-revocation.v1") != std::string::npos) {
        JsonNode rroot, rpayload;
        if (verify_sealed_object(oraw, rroot, rpayload) &&
            arg_str(rroot, "schema") == "t81.capability-revocation.v1") {
          const auto rm_it = rpayload.obj.find("meaning");
          if (rm_it != rpayload.obj.end() &&
              arg_str(rm_it->second, "grant_canonfs_ref") == grant_ref_hex) {
            out.code = "ERR_ELEVATION_REVOKED";
            out.error = "grant has been permanently revoked by a signed revocation receipt";
            return out;
          }
        }
      } else if (oraw.find("t81.provider.evidence.v1") != std::string::npos &&
                 oraw.find("elevation_grant_ref") != std::string::npos) {
        JsonNode eroot, epayload;
        if (verify_sealed_object(oraw, eroot, epayload) &&
            arg_str(eroot, "schema") == "t81.provider.evidence.v1") {
          const auto ev_it = epayload.obj.find("evidence");
          if (ev_it != epayload.obj.end() &&
              arg_str(ev_it->second, "elevation_grant_ref") == grant_ref_hex) {
            int64_t trit_val = 0;
            if (arg_int64_strict(ev_it->second, "transition_verdict_trit", trit_val, 0) &&
                trit_val == 1) {
              ++out.uses_consumed;
            }
          }
        }
      }
    }
  }

  if (out.uses_consumed >= out.max_uses) {
    out.code = "ERR_ELEVATION_BUDGET_EXHAUSTED";
    out.error = "grant max_uses budget has been exhausted";
    return out;
  }

  out.valid = true;
  out.code = "OK";
  return out;
}

struct EffectiveCryptoEpoch {
  bool ok = false;
  std::string mode;
  std::string source;
  std::string err_code;
  std::string err_msg;
};

EffectiveCryptoEpoch resolve_effective_crypto_epoch(const fs::path& policy_path,
                                                    const std::string& cli_mode,
                                                    const std::string& default_mode) {
  EffectiveCryptoEpoch out;
  std::string mode = cli_mode.empty() ? default_mode : cli_mode;
  if (crypto_epoch_rank(mode) < 0) {
    out.err_code = "ERR_INVALID_POLICY_MODE";
    out.err_msg = "unsupported --policy-mode (expected permissive-classical, "
                  "quarantine-classical, require-hybrid-pqc, or require-hash-based-pqc)";
    return out;
  }
  std::string source = cli_mode.empty() ? "default" : "cli";

  if (!policy_path.empty()) {
    std::vector<uint8_t> policy_bytes;
    if (!read_plain_file(policy_path, policy_bytes)) {
      out.err_code = "ERR_POLICY_IO";
      out.err_msg = "could not read --policy file";
      return out;
    }
    const std::string policy_text(policy_bytes.begin(), policy_bytes.end());
    const CryptoEpochResolution pol = resolve_crypto_epoch(policy_text);
    if (!pol.ok) {
      out.err_code = "ERR_INVALID_POLICY_MODE";
      out.err_msg = "unsupported crypto-epoch directive in --policy: " + pol.invalid_value;
      return out;
    }
    if (pol.present) {
      if (cli_mode.empty()) {
        mode = pol.mode;
        source = "axion_root.apl";
      } else {
        mode = stricter_crypto_epoch(pol.mode, cli_mode);
        source = (mode == pol.mode && pol.mode != cli_mode) ? "axion_root.apl(floor)"
                                                            : "axion_root.apl+cli";
      }
    }
  }

  out.ok = true;
  out.mode = mode;
  out.source = source;
  return out;
}

struct SigEnvelopeEval {
  bool ok = false;
  int trit = -1;
  std::string verdict = "deny";
  std::string reason = "policy_denied";
  std::string err_code;
  std::string err_msg;
  std::vector<std::string> verified_algs;
};

std::string python_json_escape(std::string_view input) {
  static constexpr char kHex[] = "0123456789abcdef";
  std::string out;
  out.reserve(input.size() + 8);
  size_t i = 0;
  while (i < input.size()) {
    const unsigned char uc = static_cast<unsigned char>(input[i]);
    if (uc < 0x80U) {
      switch (input[i]) {
        case '"':
          out += "\\\"";
          break;
        case '\\':
          out += "\\\\";
          break;
        case '\b':
          out += "\\b";
          break;
        case '\f':
          out += "\\f";
          break;
        case '\n':
          out += "\\n";
          break;
        case '\r':
          out += "\\r";
          break;
        case '\t':
          out += "\\t";
          break;
        default:
          if (uc < 0x20U || uc == 0x7FU) {
            out += "\\u00";
            out.push_back(kHex[(uc >> 4U) & 0x0FU]);
            out.push_back(kHex[uc & 0x0FU]);
          } else {
            out.push_back(static_cast<char>(uc));
          }
          break;
      }
      ++i;
      continue;
    }
    uint32_t cp = 0;
    size_t need = 0;
    if ((uc & 0xE0U) == 0xC0U) {
      cp = uc & 0x1FU;
      need = 1;
    } else if ((uc & 0xF0U) == 0xE0U) {
      cp = uc & 0x0FU;
      need = 2;
    } else if ((uc & 0xF8U) == 0xF0U) {
      cp = uc & 0x07U;
      need = 3;
    } else {
      out += "\\ufffd";
      ++i;
      continue;
    }
    if (i + need >= input.size()) {
      out += "\\ufffd";
      break;
    }
    bool ok = true;
    for (size_t k = 1; k <= need; ++k) {
      const unsigned char cc = static_cast<unsigned char>(input[i + k]);
      if ((cc & 0xC0U) != 0x80U) {
        ok = false;
        break;
      }
      cp = (cp << 6U) | (cc & 0x3FU);
    }
    if (!ok) {
      out += "\\ufffd";
      ++i;
      continue;
    }
    i += need + 1;
    auto emit_u = [&](uint32_t unit) {
      out += "\\u";
      out.push_back(kHex[(unit >> 12U) & 0x0FU]);
      out.push_back(kHex[(unit >> 8U) & 0x0FU]);
      out.push_back(kHex[(unit >> 4U) & 0x0FU]);
      out.push_back(kHex[unit & 0x0FU]);
    };
    if (cp <= 0xFFFFU) {
      emit_u(cp);
    } else {
      cp -= 0x10000U;
      emit_u(0xD800U + (cp >> 10U));
      emit_u(0xDC00U + (cp & 0x3FFU));
    }
  }
  return out;
}

std::string canonical_json_node(const JsonNode& n) {
  switch (n.kind) {
    case JsonNode::Kind::String:
      return "\"" + python_json_escape(n.str) + "\"";
    case JsonNode::Kind::Array: {
      std::string out = "[";
      for (size_t i = 0; i < n.arr.size(); ++i) {
        if (i > 0) out += ",";
        out += canonical_json_node(n.arr[i]);
      }
      out += "]";
      return out;
    }
    case JsonNode::Kind::Object: {
      std::map<std::string, const JsonNode*> ordered;
      for (const auto& kv : n.obj) ordered.emplace(kv.first, &kv.second);
      std::string out = "{";
      bool first = true;
      for (const auto& kv : ordered) {
        if (!first) out += ",";
        first = false;
        out += "\"" + python_json_escape(kv.first) + "\":";
        out += canonical_json_node(*kv.second);
      }
      out += "}";
      return out;
    }
    default:
      return n.raw.empty() ? n.str : n.raw;
  }
}

std::string sha3_512_prefixed_bytes(std::span<const uint8_t> bytes) {
  return "sha3-512:" + t81::crypto::sha3_512_hex(bytes);
}

std::string sha3_512_prefixed_text(std::string_view text) {
  return sha3_512_prefixed_bytes(
      std::span<const uint8_t>(reinterpret_cast<const uint8_t*>(text.data()), text.size()));
}

int64_t json_int_or(const JsonNode& obj, const std::string& key, int64_t fallback) {
  const auto it = obj.obj.find(key);
  if (it == obj.obj.end()) return fallback;
  if (it->second.kind == JsonNode::Kind::Number) {
    try {
      return std::stoll(it->second.raw.empty() ? it->second.str : it->second.raw);
    } catch (...) {
      return fallback;
    }
  }
  return fallback;
}

std::string json_str_or(const JsonNode& obj, const std::string& key, std::string_view fallback) {
  const auto it = obj.obj.find(key);
  if (it == obj.obj.end() || it->second.kind != JsonNode::Kind::String)
    return std::string(fallback);
  return it->second.str;
}

bool canonical_endpoint(const JsonNode& ep, std::string& out) {
  if (ep.kind != JsonNode::Kind::Object) return false;
  const std::string host = json_str_or(ep, "host", "");
  if (host.empty()) return false;
  const int64_t port = json_int_or(ep, "port", 0);
  const std::string protocol = json_str_or(ep, "protocol", "tcp");
  const int64_t priority = json_int_or(ep, "priority", 10);
  const int64_t weight = json_int_or(ep, "weight", 100);
  out = "{\"host\":\"" + python_json_escape(host) + "\",\"port\":" + std::to_string(port) +
        ",\"priority\":" + std::to_string(priority) + ",\"protocol\":\"" +
        python_json_escape(protocol) + "\",\"weight\":" + std::to_string(weight) + "}";
  return true;
}

bool canonical_descriptor(const JsonNode& desc, std::string& out) {
  if (desc.kind != JsonNode::Kind::Object) return false;
  const auto eps_it = desc.obj.find("endpoints");
  if (eps_it == desc.obj.end() || eps_it->second.kind != JsonNode::Kind::Array ||
      eps_it->second.arr.empty()) {
    return false;
  }
  std::string endpoints = "[";
  for (size_t i = 0; i < eps_it->second.arr.size(); ++i) {
    std::string ep;
    if (!canonical_endpoint(eps_it->second.arr[i], ep)) return false;
    if (i > 0) endpoints += ",";
    endpoints += ep;
  }
  endpoints += "]";
  out = "{\"descriptor_sha3_512\":\"" +
        python_json_escape(json_str_or(desc, "descriptor_sha3_512", "")) +
        "\",\"endpoints\":" + endpoints +
        ",\"issued_tick\":" + std::to_string(json_int_or(desc, "issued_tick", 0)) +
        ",\"namespace\":\"" + python_json_escape(json_str_or(desc, "namespace", "default")) +
        "\",\"schema\":\"" + python_json_escape(json_str_or(desc, "schema", "")) +
        "\",\"service_id\":\"" + python_json_escape(json_str_or(desc, "service_id", "")) +
        "\",\"service_name\":\"" + python_json_escape(json_str_or(desc, "service_name", "")) +
        "\",\"ttl_seconds\":" + std::to_string(json_int_or(desc, "ttl_seconds", 0)) + "}";
  return true;
}

bool reconstruct_handoff_signed_body(const JsonNode& root, std::string& body_out) {
  const auto src_it = root.obj.find("source_descriptor");
  const auto dst_it = root.obj.find("target_descriptor");
  const auto refs_it = root.obj.find("receipt_refs");
  if (src_it == root.obj.end() || dst_it == root.obj.end() || refs_it == root.obj.end() ||
      refs_it->second.kind != JsonNode::Kind::Array) {
    return false;
  }
  std::string src;
  std::string dst;
  if (!canonical_descriptor(src_it->second, src) || !canonical_descriptor(dst_it->second, dst)) {
    return false;
  }
  std::string refs = "[";
  for (size_t i = 0; i < refs_it->second.arr.size(); ++i) {
    if (refs_it->second.arr[i].kind != JsonNode::Kind::String) return false;
    if (i > 0) refs += ",";
    refs += "\"" + python_json_escape(refs_it->second.arr[i].str) + "\"";
  }
  refs += "]";
  body_out = "{\"elevation_grant_ref\":\"" +
             python_json_escape(json_str_or(root, "elevation_grant_ref", "")) +
             "\",\"receipt_refs\":" + refs +
             ",\"schema\":\"t81.federated-handoff.v1\",\"source_descriptor\":" + src +
             ",\"summary\":\"" + python_json_escape(json_str_or(root, "summary", "")) +
             "\",\"target_descriptor\":" + dst + "}";
  return true;
}

bool load_pem_text(const std::string& value, std::string& pem_out) {
  if (value.find("-----BEGIN") != std::string::npos) {
    pem_out = value;
    return true;
  }
  std::ifstream in(value);
  if (!in) return false;
  std::ostringstream ss;
  ss << in.rdbuf();
  pem_out = ss.str();
  return !pem_out.empty();
}

bool parse_pubkey_arg(const std::string& spec, std::unordered_map<std::string, std::string>& keys,
                      std::string& err) {
  const auto eq = spec.find('=');
  if (eq == std::string::npos || eq == 0 || eq + 1 >= spec.size()) {
    err = "--pubkey requires <key_id>=<pem-path>";
    return false;
  }
  std::string pem;
  if (!load_pem_text(spec.substr(eq + 1), pem)) {
    err = "could not read public key for " + spec.substr(0, eq);
    return false;
  }
  keys[spec.substr(0, eq)] = std::move(pem);
  return true;
}

bool load_keys_file(const fs::path& path, std::unordered_map<std::string, std::string>& keys,
                    std::string& err) {
  std::vector<uint8_t> raw_bytes;
  if (!read_plain_file(path, raw_bytes)) {
    err = "could not read --keys file";
    return false;
  }
  const std::string raw(raw_bytes.begin(), raw_bytes.end());
  JsonNode root;
  ScopedJsonParser parser(raw);
  if (!parser.parse(root) || root.kind != JsonNode::Kind::Object) {
    err = "--keys file must be a JSON object of key_id to PEM or path";
    return false;
  }
  for (const auto& kv : root.obj) {
    if (kv.second.kind != JsonNode::Kind::String) {
      err = "--keys values must be strings";
      return false;
    }
    std::string pem;
    if (!load_pem_text(kv.second.str, pem)) {
      err = "could not read public key for " + kv.first;
      return false;
    }
    keys[kv.first] = std::move(pem);
  }
  return true;
}

bool openssl_pkeyutl_verify(const std::string& alg, const std::string& public_key_pem,
                            std::span<const uint8_t> payload, std::span<const uint8_t> signature) {
  const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
  const fs::path dir = fs::temp_directory_path() / ("t81-sig-verify-" + std::to_string(stamp));
  std::error_code ec;
  fs::create_directories(dir, ec);
  if (ec) return false;
  const fs::path pub_p = dir / "pub.pem";
  const fs::path msg_p = dir / "msg.bin";
  const fs::path sig_p = dir / "sig.bin";
  {
    std::ofstream pub(pub_p);
    std::ofstream msg(msg_p, std::ios::binary);
    std::ofstream sig(sig_p, std::ios::binary);
    if (!pub || !msg || !sig) {
      fs::remove_all(dir, ec);
      return false;
    }
    pub << public_key_pem;
    msg.write(reinterpret_cast<const char*>(payload.data()),
              static_cast<std::streamsize>(payload.size()));
    sig.write(reinterpret_cast<const char*>(signature.data()),
              static_cast<std::streamsize>(signature.size()));
  }
  std::ostringstream cmd;
#if defined(_WIN32)
  cmd << "openssl pkeyutl -verify -pubin -inkey \"" << pub_p.string() << "\" -in \""
      << msg_p.string() << "\" -sigfile \"" << sig_p.string() << "\"";
#else
  cmd << "openssl pkeyutl -verify -pubin -inkey '" << pub_p.string() << "' -in '" << msg_p.string()
      << "' -sigfile '" << sig_p.string() << "'";
#endif
  if (alg == "ed25519") cmd << " -rawin";
  cmd << " >";
#if defined(_WIN32)
  cmd << "NUL 2>&1";
#else
  cmd << "/dev/null 2>&1";
#endif
  const int rc = std::system(cmd.str().c_str());
  fs::remove_all(dir, ec);
  return rc == 0;
}

bool verify_signature_bytes(const std::string& alg, const std::string& public_key_pem,
                            std::span<const uint8_t> payload, std::string_view sig_b64) {
  auto sig = t81::crypto::base64_decode(sig_b64);
  if (!sig.has_value() || sig->empty()) return false;
  if (alg == "ed25519") {
    auto pub = t81::crypto::import_public_key_pem(public_key_pem);
    if (!pub.has_value() || sig->size() != 64) return false;
    std::array<uint8_t, 64> sig_arr{};
    std::copy(sig->begin(), sig->end(), sig_arr.begin());
    return t81::crypto::ed25519_verify(*pub, payload, sig_arr);
  }
  return openssl_pkeyutl_verify(alg, public_key_pem, payload, *sig);
}

SigEnvelopeEval evaluate_sig_envelope_node(
    const JsonNode& env, const std::string& policy_mode, std::span<const uint8_t> payload,
    const std::unordered_map<std::string, std::string>& public_keys) {
  SigEnvelopeEval out;
  if (env.kind != JsonNode::Kind::Object || arg_str(env, "schema") != "t81.sig-envelope.v1" ||
      arg_str(env, "hash_alg") != "sha3-512") {
    out.err_code = "ERR_INVALID_SIGNATURE_ENVELOPE";
    out.err_msg = "signature_envelope must be t81.sig-envelope.v1 with hash_alg=sha3-512";
    return out;
  }
  if (payload.empty()) {
    out.err_code = "ERR_MISSING_PAYLOAD";
    out.err_msg = "cryptographic verification requires the signed payload bytes";
    return out;
  }
  if (public_keys.empty()) {
    out.err_code = "ERR_MISSING_PUBLIC_KEYS";
    out.err_msg = "cryptographic verification requires --pubkey <key_id>=<pem> or --keys <file>";
    return out;
  }
  const std::string claimed_digest = arg_str(env, "payload_sha3_512");
  const std::string actual_digest = sha3_512_prefixed_bytes(payload);
  if (claimed_digest != actual_digest) {
    out.err_code = "ERR_PAYLOAD_DIGEST_MISMATCH";
    out.err_msg = "payload_sha3_512 does not match the signed payload";
    return out;
  }

  const auto sigs_it = env.obj.find("signatures");
  if (sigs_it == env.obj.end() || sigs_it->second.kind != JsonNode::Kind::Array ||
      sigs_it->second.arr.empty()) {
    out.err_code = "ERR_MISSING_SIGNATURES";
    out.err_msg = "signature_envelope contains no signatures";
    return out;
  }

  bool has_classical = false;
  bool has_pqc = false;
  bool has_hash_pqc = false;
  for (const auto& s : sigs_it->second.arr) {
    if (s.kind != JsonNode::Kind::Object) {
      out.err_code = "ERR_MALFORMED_SIGNATURE";
      out.err_msg = "signature entry not an object";
      return out;
    }
    const std::string alg = arg_str(s, "alg");
    const bool is_classical = (alg == "ed25519");
    const bool is_lattice = (alg == "ml-dsa-65" || alg == "ml-dsa-87");
    const bool is_hash_pqc = (alg == "slh-dsa-shake-256f" || alg == "slh-dsa-shake-256s");
    if (!is_classical && !is_lattice && !is_hash_pqc) {
      out.err_code = "ERR_UNAPPROVED_ALGORITHM";
      out.err_msg = "unapproved signature algorithm: " + alg;
      return out;
    }
    const std::string key_id = arg_str(s, "key_id");
    const std::string sig_b64 = arg_str(s, "sig_b64");
    if (sig_b64.empty() || key_id.empty()) {
      out.err_code = "ERR_SIGNATURE_UNVERIFIED";
      out.err_msg = "signature entry is incomplete: " + alg;
      return out;
    }
    const auto key_it = public_keys.find(key_id);
    if (key_it == public_keys.end() ||
        !verify_signature_bytes(alg, key_it->second, payload, sig_b64)) {
      out.err_code = "ERR_SIGNATURE_UNVERIFIED";
      out.err_msg = "signature failed cryptographic verification: " + alg;
      return out;
    }
    if (is_classical) has_classical = true;
    if (is_lattice || is_hash_pqc) has_pqc = true;
    if (is_hash_pqc) has_hash_pqc = true;
    out.verified_algs.push_back(alg);
  }

  out.ok = true;
  if (policy_mode == "permissive-classical") {
    out.trit = 1;
    out.verdict = "allow";
    out.reason = "verified_approved_signature";
  } else if (policy_mode == "quarantine-classical") {
    if (has_pqc) {
      out.trit = 1;
      out.verdict = "allow";
      out.reason = "verified_pqc_signature";
    } else {
      out.trit = 0;
      out.verdict = "quarantine";
      out.reason = "classical_only_signature_quarantined";
    }
  } else if (policy_mode == "require-hybrid-pqc") {
    if (has_classical && has_pqc) {
      out.trit = 1;
      out.verdict = "allow";
      out.reason = "verified_hybrid_classical_and_pqc";
    } else {
      out.trit = -1;
      out.verdict = "deny";
      out.reason = "missing_hybrid_classical_and_pqc_pair";
    }
  } else if (policy_mode == "require-hash-based-pqc") {
    if (has_hash_pqc) {
      out.trit = 1;
      out.verdict = "allow";
      out.reason = "verified_fips205_hash_based_pqc";
    } else {
      out.trit = -1;
      out.verdict = "deny";
      out.reason = "missing_fips205_hash_based_pqc";
    }
  }
  return out;
}

int handle_verify_handoff(const Args& args) {
  const std::string schema = "t81.handoff-verify.v1";
  fs::path bundle_path;
  fs::path policy_path = args.policy.value_or(fs::path{});
  fs::path keys_path;
  std::string cli_policy_mode;
  bool json_out = false;
  std::unordered_map<std::string, std::string> public_keys;

  for (size_t i = 1; i < args.command_args.size(); ++i) {
    const std::string& tok = args.command_args[i];
    if (tok == "--bundle" && i + 1 < args.command_args.size()) {
      bundle_path = args.command_args[++i];
    } else if (tok == "--policy" && i + 1 < args.command_args.size()) {
      policy_path = args.command_args[++i];
    } else if (tok == "--policy-mode" && i + 1 < args.command_args.size()) {
      cli_policy_mode = args.command_args[++i];
    } else if (tok == "--pubkey" && i + 1 < args.command_args.size()) {
      std::string key_err;
      if (!parse_pubkey_arg(args.command_args[++i], public_keys, key_err)) {
        return emit_err(json_out, schema, "ERR_INVALID_PUBKEY", key_err);
      }
    } else if (tok == "--keys" && i + 1 < args.command_args.size()) {
      keys_path = args.command_args[++i];
    } else if (tok == "--json") {
      json_out = true;
    }
  }
  if (!keys_path.empty()) {
    std::string key_err;
    if (!load_keys_file(keys_path, public_keys, key_err)) {
      return emit_err(json_out, schema, "ERR_INVALID_KEYS", key_err);
    }
  }

  if (bundle_path.empty()) {
    return emit_err(json_out, schema, "ERR_MISSING_ARG", "--bundle <handoff.json> is required");
  }
  const EffectiveCryptoEpoch eff =
      resolve_effective_crypto_epoch(policy_path, cli_policy_mode, "require-hybrid-pqc");
  if (!eff.ok) {
    return emit_err(json_out, schema, eff.err_code, eff.err_msg);
  }
  const std::string& policy_mode = eff.mode;

  std::vector<uint8_t> raw_bytes;
  if (!read_plain_file(bundle_path, raw_bytes)) {
    return emit_err(json_out, schema, "ERR_BUNDLE_IO", "could not read --bundle file");
  }
  const std::string raw(raw_bytes.begin(), raw_bytes.end());
  JsonNode root;
  ScopedJsonParser parser(raw);
  if (!parser.parse(root) || root.kind != JsonNode::Kind::Object) {
    return emit_err(json_out, schema, "ERR_MALFORMED_JSON", "handoff bundle is not valid JSON");
  }
  if (arg_str(root, "schema") != "t81.federated-handoff.v1") {
    return emit_err(json_out, schema, "ERR_UNSUPPORTED_SCHEMA",
                    "expected schema t81.federated-handoff.v1");
  }

  const std::string handoff_sha = arg_str(root, "handoff_sha3_512");
  if (handoff_sha.rfind("sha3-512:", 0) != 0 || handoff_sha.size() != 137) {
    return emit_err(json_out, schema, "ERR_INVALID_DIGEST",
                    "handoff_sha3_512 must be a valid sha3-512:<128-hex> digest");
  }
  JsonNode unsigned_copy = root;
  unsigned_copy.obj.erase("handoff_sha3_512");
  const std::string computed_digest = sha3_512_prefixed_text(canonical_json_node(unsigned_copy));
  if (computed_digest != handoff_sha) {
    return emit_err(json_out, schema, "ERR_HANDOFF_TAMPERED",
                    "handoff_sha3_512 does not match the canonical bundle digest");
  }

  static constexpr std::string_view kBase81Alphabet =
      "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_.~!$&()*+,;=@^:|?";
  auto valid_b81_id = [](const std::string& sid) -> bool {
    if (sid.rfind("b81:", 0) != 0 || sid.size() != 28) return false;
    for (size_t i = 4; i < sid.size(); ++i) {
      if (kBase81Alphabet.find(sid[i]) == std::string_view::npos) return false;
    }
    return true;
  };
  auto check_desc = [&](const std::string& key, std::string& out_sid) -> bool {
    const auto it = root.obj.find(key);
    if (it == root.obj.end() || it->second.kind != JsonNode::Kind::Object) return false;
    if (arg_str(it->second, "schema") != "t81.rfc00d0-service-descriptor.v1") return false;
    out_sid = arg_str(it->second, "service_id");
    return valid_b81_id(out_sid);
  };
  std::string src_sid, dst_sid;
  if (!check_desc("source_descriptor", src_sid) || !check_desc("target_descriptor", dst_sid)) {
    return emit_err(json_out, schema, "ERR_INVALID_DESCRIPTOR",
                    "source_descriptor or target_descriptor failed RFC-00D0 validation");
  }

  const auto refs_it = root.obj.find("receipt_refs");
  if (refs_it == root.obj.end() || refs_it->second.kind != JsonNode::Kind::Array ||
      refs_it->second.arr.empty()) {
    return emit_err(json_out, schema, "ERR_MISSING_RECEIPT_REFS",
                    "handoff bundle requires at least one RFC-00D4 receipt_ref");
  }

  const auto env_it = root.obj.find("signature_envelope");
  if (env_it == root.obj.end()) {
    return emit_err(json_out, schema, "ERR_INVALID_SIGNATURE_ENVELOPE",
                    "signature_envelope must be t81.sig-envelope.v1 with hash_alg=sha3-512");
  }
  std::string signed_body;
  if (!reconstruct_handoff_signed_body(root, signed_body)) {
    return emit_err(json_out, schema, "ERR_INVALID_DESCRIPTOR",
                    "could not reconstruct the canonical signed handoff body");
  }
  const auto payload = std::span<const uint8_t>(
      reinterpret_cast<const uint8_t*>(signed_body.data()), signed_body.size());
  const SigEnvelopeEval ev =
      evaluate_sig_envelope_node(env_it->second, policy_mode, payload, public_keys);
  if (!ev.ok) {
    return emit_err(json_out, schema, ev.err_code, ev.err_msg);
  }

  if (json_out) {
    std::string algs_json = "[";
    for (size_t i = 0; i < ev.verified_algs.size(); ++i) {
      if (i > 0) algs_json += ",";
      algs_json += "\"" + json_escape_mcp(ev.verified_algs[i]) + "\"";
    }
    algs_json += "]";
    std::cout << "{\"schema\":\"" << schema << "\",\"ok\":" << (ev.trit == 1 ? "true" : "false")
              << ",\"trit\":" << ev.trit << ",\"verdict\":\"" << ev.verdict << "\",\"reason\":\""
              << ev.reason << "\",\"policy_mode\":\"" << policy_mode << "\",\"policy_source\":\""
              << json_escape_mcp(eff.source) << "\",\"source_service_id\":\""
              << json_escape_mcp(src_sid) << "\",\"target_service_id\":\""
              << json_escape_mcp(dst_sid) << "\",\"verified_algs\":" << algs_json
              << ",\"handoff_sha3_512\":\"" << json_escape_mcp(handoff_sha) << "\"}\n";
  } else {
    std::cout << "Federated handoff [" << ev.verdict << ", trit=" << ev.trit << "]: " << src_sid
              << " -> " << dst_sid << " (" << ev.reason << ")\n";
  }
  return ev.trit == 1 ? 0 : (ev.trit == 0 ? 2 : 1);
}

int handle_verify_envelope(const Args& args) {
  const std::string schema = "t81.sig-envelope-verify.v1";
  fs::path envelope_path;
  fs::path payload_path;
  fs::path policy_path = args.policy.value_or(fs::path{});
  fs::path keys_path;
  std::string cli_policy_mode;
  bool json_out = false;
  std::unordered_map<std::string, std::string> public_keys;

  for (size_t i = 1; i < args.command_args.size(); ++i) {
    const std::string& tok = args.command_args[i];
    if (tok == "--envelope" && i + 1 < args.command_args.size()) {
      envelope_path = args.command_args[++i];
    } else if (tok == "--payload" && i + 1 < args.command_args.size()) {
      payload_path = args.command_args[++i];
    } else if (tok == "--policy" && i + 1 < args.command_args.size()) {
      policy_path = args.command_args[++i];
    } else if (tok == "--policy-mode" && i + 1 < args.command_args.size()) {
      cli_policy_mode = args.command_args[++i];
    } else if (tok == "--pubkey" && i + 1 < args.command_args.size()) {
      std::string key_err;
      if (!parse_pubkey_arg(args.command_args[++i], public_keys, key_err)) {
        return emit_err(json_out, schema, "ERR_INVALID_PUBKEY", key_err);
      }
    } else if (tok == "--keys" && i + 1 < args.command_args.size()) {
      keys_path = args.command_args[++i];
    } else if (tok == "--json") {
      json_out = true;
    }
  }
  if (!keys_path.empty()) {
    std::string key_err;
    if (!load_keys_file(keys_path, public_keys, key_err)) {
      return emit_err(json_out, schema, "ERR_INVALID_KEYS", key_err);
    }
  }

  if (envelope_path.empty()) {
    return emit_err(json_out, schema, "ERR_MISSING_ARG",
                    "--envelope <sig_envelope.json> is required");
  }
  if (payload_path.empty()) {
    return emit_err(json_out, schema, "ERR_MISSING_ARG",
                    "--payload <file> is required for cryptographic envelope verification");
  }
  const EffectiveCryptoEpoch eff =
      resolve_effective_crypto_epoch(policy_path, cli_policy_mode, "quarantine-classical");
  if (!eff.ok) {
    return emit_err(json_out, schema, eff.err_code, eff.err_msg);
  }
  const std::string& policy_mode = eff.mode;

  std::vector<uint8_t> raw_bytes;
  if (!read_plain_file(envelope_path, raw_bytes)) {
    return emit_err(json_out, schema, "ERR_ENVELOPE_IO", "could not read --envelope file");
  }
  const std::string raw(raw_bytes.begin(), raw_bytes.end());
  JsonNode root;
  ScopedJsonParser parser(raw);
  if (!parser.parse(root) || root.kind != JsonNode::Kind::Object) {
    return emit_err(json_out, schema, "ERR_MALFORMED_JSON", "signature envelope is not valid JSON");
  }
  const std::string payload_sha = arg_str(root, "payload_sha3_512");
  if (payload_sha.rfind("sha3-512:", 0) != 0 || payload_sha.size() != 137) {
    return emit_err(json_out, schema, "ERR_INVALID_DIGEST",
                    "payload_sha3_512 must be a valid sha3-512:<128-hex> digest");
  }

  std::vector<uint8_t> payload_bytes;
  if (!read_plain_file(payload_path, payload_bytes)) {
    return emit_err(json_out, schema, "ERR_PAYLOAD_IO", "could not read --payload file");
  }
  const SigEnvelopeEval ev = evaluate_sig_envelope_node(
      root, policy_mode, std::span<const uint8_t>(payload_bytes.data(), payload_bytes.size()),
      public_keys);
  if (!ev.ok) {
    return emit_err(json_out, schema, ev.err_code, ev.err_msg);
  }

  if (json_out) {
    std::string algs_json = "[";
    for (size_t i = 0; i < ev.verified_algs.size(); ++i) {
      if (i > 0) algs_json += ",";
      algs_json += "\"" + json_escape_mcp(ev.verified_algs[i]) + "\"";
    }
    algs_json += "]";
    std::cout << "{\"schema\":\"" << schema << "\",\"ok\":" << (ev.trit == 1 ? "true" : "false")
              << ",\"trit\":" << ev.trit << ",\"verdict\":\"" << ev.verdict << "\",\"reason\":\""
              << ev.reason << "\",\"policy_mode\":\"" << policy_mode << "\",\"policy_source\":\""
              << json_escape_mcp(eff.source) << "\",\"verified_algs\":" << algs_json
              << ",\"payload_sha3_512\":\"" << json_escape_mcp(payload_sha) << "\"}\n";
  } else {
    std::cout << "Signature envelope [" << ev.verdict << ", trit=" << ev.trit << "] (" << ev.reason
              << ", policy=" << policy_mode << ")\n";
  }
  return ev.trit == 1 ? 0 : (ev.trit == 0 ? 2 : 1);
}

int handle_verify_packet(const Args& args) {
  const std::string schema = "t81.eval-packet-verify.v1";
  fs::path packet_dir;
  bool json_out = false;

  for (size_t i = 1; i < args.command_args.size(); ++i) {
    const std::string& tok = args.command_args[i];
    if (tok == "--packet" && i + 1 < args.command_args.size()) {
      packet_dir = args.command_args[++i];
    } else if (tok == "--json") {
      json_out = true;
    }
  }

  if (packet_dir.empty()) {
    return emit_err(json_out, schema, "ERR_MISSING_ARG", "--packet <dir> is required");
  }
  const fs::path manifest_path = packet_dir / "packet_manifest.json";
  std::vector<uint8_t> raw_bytes;
  if (!read_plain_file(manifest_path, raw_bytes)) {
    return emit_err(json_out, schema, "ERR_MISSING_MANIFEST",
                    "could not read packet_manifest.json in --packet directory");
  }
  const std::string raw(raw_bytes.begin(), raw_bytes.end());
  JsonNode root;
  ScopedJsonParser parser(raw);
  if (!parser.parse(root) || root.kind != JsonNode::Kind::Object) {
    return emit_err(json_out, schema, "ERR_MALFORMED_MANIFEST",
                    "packet_manifest.json is not valid JSON");
  }
  if (arg_str(root, "schema") != "t81.eval-packet-manifest.v1") {
    return emit_err(json_out, schema, "ERR_UNSUPPORTED_MANIFEST_SCHEMA",
                    "expected schema t81.eval-packet-manifest.v1");
  }
  const std::string manifest_sha = arg_str(root, "manifest_sha3_512");
  if (manifest_sha.rfind("sha3-512:", 0) != 0 || manifest_sha.size() != 137) {
    return emit_err(json_out, schema, "ERR_INVALID_DIGEST",
                    "manifest_sha3_512 must be a valid sha3-512:<128-hex> digest");
  }

  const auto art_it = root.obj.find("artifacts");
  if (art_it == root.obj.end() || art_it->second.kind != JsonNode::Kind::Object ||
      art_it->second.obj.empty()) {
    return emit_err(json_out, schema, "ERR_MISSING_ARTIFACTS",
                    "packet_manifest.json has no artifacts map");
  }

  // Pass 1: validate all artifact names and digest formats before touching disk.
  for (const auto& [rel_name, digest_node] : art_it->second.obj) {
    if (rel_name.empty() || rel_name.find('/') != std::string::npos ||
        rel_name.find('\\') != std::string::npos || rel_name.find("..") != std::string::npos) {
      return emit_err(json_out, schema, "ERR_UNSAFE_ARTIFACT_PATH",
                      "artifact name must be a safe single-segment filename: " + rel_name);
    }
    if (digest_node.kind != JsonNode::Kind::String || digest_node.str.rfind("sha3-512:", 0) != 0 ||
        digest_node.str.size() != 137) {
      return emit_err(json_out, schema, "ERR_INVALID_DIGEST",
                      "artifact digest must be sha3-512:<128-hex>: " + rel_name);
    }
  }

  // Pass 2: verify every artifact file's canonical LF SHA3-512 digest.
  std::vector<std::string> verified_names;
  for (const auto& [rel_name, digest_node] : art_it->second.obj) {
    std::vector<uint8_t> art_bytes;
    if (!read_plain_file(packet_dir / rel_name, art_bytes)) {
      return emit_err(json_out, schema, "ERR_MISSING_ARTIFACT",
                      "missing artifact file: " + rel_name);
    }
    std::vector<uint8_t> lf_bytes;
    lf_bytes.reserve(art_bytes.size());
    for (size_t j = 0; j < art_bytes.size(); ++j) {
      if (art_bytes[j] == '\r' && j + 1 < art_bytes.size() && art_bytes[j + 1] == '\n') {
        continue;
      }
      lf_bytes.push_back(art_bytes[j]);
    }
    const std::string actual_digest = sha3_512_hex(lf_bytes);
    if (actual_digest != digest_node.str) {
      return emit_err(json_out, schema, "ERR_ARTIFACT_DIGEST_MISMATCH",
                      "SHA3-512 mismatch for artifact: " + rel_name);
    }
    verified_names.push_back(rel_name);
  }
  std::sort(verified_names.begin(), verified_names.end());

  const std::string evidence_class = arg_str(root, "evidence_class");
  const std::string promo_status = arg_str(root, "promotion_gate_status");
  if (json_out) {
    std::string arts_json = "[";
    for (size_t i = 0; i < verified_names.size(); ++i) {
      if (i > 0) arts_json += ",";
      arts_json += "\"" + json_escape_mcp(verified_names[i]) + "\"";
    }
    arts_json += "]";
    std::cout << "{\"schema\":\"" << schema << "\",\"ok\":true,\"trit\":1,\"verdict\":\"allow\","
              << "\"evidence_class\":\"" << json_escape_mcp(evidence_class)
              << "\",\"promotion_gate_status\":\"" << json_escape_mcp(promo_status)
              << "\",\"verified_artifacts\":" << arts_json << ",\"manifest_sha3_512\":\""
              << json_escape_mcp(manifest_sha) << "\"}\n";
  } else {
    std::cout << "Evidence packet VALID (" << verified_names.size()
              << " artifacts, evidence_class=" << evidence_class << ", status=" << promo_status
              << ")\n";
  }
  return 0;
}

int run_receipt_elevation_command(const Args& args) {
  if (args.command_args.empty()) return 1;
  const std::string& sub = args.command_args[0];
  if (sub == "grant-elevation") return handle_grant_elevation(args);
  if (sub == "revoke-elevation") return handle_revoke_elevation(args);
  if (sub == "verify-elevation") return handle_verify_elevation(args);
  if (sub == "verify-handoff") return handle_verify_handoff(args);
  if (sub == "verify-envelope") return handle_verify_envelope(args);
  if (sub == "verify-packet") return handle_verify_packet(args);
  return 1;
}

}  // namespace t81::cli
