#pragma once

#include <filesystem>
#include <string>

#include "cli/cli/core/cli_args.hpp"

namespace t81::cli {

struct ElevationVerifyResult {
  bool valid = false;
  std::string code;
  std::string error;
  std::string agent_id;
  std::string approver_id;
  std::string scope_glob;
  std::string parent_policy_sha3_512;
  int64_t uses_consumed = 0;
  int64_t max_uses = 0;
};

// Fail-closed verification of a signed RFC-00D9 t81.capability-elevation.v1 grant
// in a CanonFS receipt ledger against the active axion_root.apl SHA3-512 digest.
ElevationVerifyResult verify_elevation_grant_in_ledger(
    const std::filesystem::path& ledger_dir, const std::string& grant_ref_hex,
    const std::string& active_policy_sha3_512, const std::string& expected_agent_id = {},
    const std::string& now_utc = {});

// Implements RFC-00D9 offline capability elevation subcommands under `t81 receipt`:
//   - t81 receipt grant-elevation
//   - t81 receipt revoke-elevation
//   - t81 receipt verify-elevation
int run_receipt_elevation_command(const Args& args);

}  // namespace t81::cli
