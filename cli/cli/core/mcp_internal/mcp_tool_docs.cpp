#include "cli/cli/core/mcp_internal/mcp_tool_docs.hpp"

#include "cli/cli/core/mcp_internal/mcp_json.hpp"

#include <string_view>
#include <unordered_map>

namespace t81::cli::mcp_detail {

namespace {

using DocTable = std::unordered_map<std::string_view, std::string_view>;

const DocTable& param_docs() {
  static const DocTable docs = {
      {"policy_path", "Path to the Axion .apl policy file, usually axion_root.apl."},
      {"compact", "Return a short text summary and the full result in result.structured."},
      {"model_hash", "SHA3-512 digest (sha3-512:<hex>) to check against the policy allowlist."},
      {"action_type", "Action name used to look up an action-policy:<name>=<mode> floor."},
      {"artifact_path", "Path to the artifact file whose admission is evaluated."},
      {"mode", "Requested enforcement mode. It cannot go below the policy floor."},
      {"canonfs_root", "Path to a CanonFS store directory."},
      {"path", "Path to the file to hash."},
      {"repo_root", "Workspace directory to inspect. Defaults to the working directory."},
      {"target_path", "Existing file to change in this transaction."},
      {"target_paths", "Existing files to change together in one group transaction."},
      {"backup_dir", "Directory where pre-change backups and staging files are written."},
      {"agent_id", "Identifier of the calling agent, recorded on transactions and receipts."},
      {"isolated", "Write changes to the returned staging_path so the target stays untouched "
                   "until commit. Defaults to false."},
      {"tx_id", "Transaction id returned by t81.tx_begin."},
      {"expected_parent_sha3_512", "Expected SHA3-512 of the live target file before commit."},
      {"sbdr_path", "Optional SBDR1T2D weight file to validate before commit."},
      {"bytecode_hex", "Hex-encoded TISC subgraph bytecode."},
      {"bytecode_path", "Path to a TISC subgraph bytecode file."},
      {"max_abs_err", "Maximum absolute error from a VM-path check. Must be 0 to commit."},
      {"dualrail_fallback_count", "Dual-Rail fallback count from a VM run. Must be 0 to commit."},
      {"repeat_sha3_identical", "Whether repeated runs produced the same SHA3 digest. Must be "
                                "true to commit."},
      {"auto_abort_on_deny", "Roll back the transaction when commit is refused. Always on for "
                             "isolated transactions."},
      {"source_plane", "Plane that produced the change. Defaults to deterministic."},
      {"target_plane", "Plane that receives the change. Defaults to deterministic."},
      {"transition_kind", "execution_path within one plane, or transition_path across planes."},
      {"reproducibility_class", "Reproducibility class recorded on the receipt. Defaults to "
                                "deterministic only after a verified VM repeat run."},
      {"hybrid_reconciled", "Set when a stochastic change was reconciled before entering the "
                            "deterministic plane."},
      {"hybrid_verdict_trit", "Reconciliation verdict: -1 vetoes, 0 defers, +1 proceeds."},
      {"state_a_ref", "Expected SHA3-512 of the target file before the transaction."},
      {"expected_read_hashes", "Map of file paths to the SHA3-512 digests read earlier. Commit "
                               "fails if any file changed."},
      {"justification", "Reason for the change, kept with a quarantined deferral for review."},
      {"alternatives", "Other options the agent considered, kept with a quarantined deferral."},
      {"elevation_grant_ref", "64-character hex reference to an RFC-00D9 elevation grant."},
      {"ledger_dir", "Receipt ledger directory. Defaults to .t81_receipt_ledger."},
      {"now_utc", "UTC timestamp such as 2027-01-01T00:00:00Z used to check grant expiry."},
      {"base_pos_path", "Positive rail file of the base Dual-Rail weights."},
      {"base_neg_path", "Negative rail file of the base Dual-Rail weights."},
      {"candidate_pos_path", "Positive rail file of the candidate Dual-Rail weights."},
      {"candidate_neg_path", "Negative rail file of the candidate Dual-Rail weights."},
      {"max_flip_pct", "Maximum allowed percentage of flipped weights, from 0 to 100."},
      {"index_pos_path", "Positive rail file of the memory index."},
      {"index_neg_path", "Negative rail file of the memory index."},
      {"query_pos_path", "Positive rail file of the query vector."},
      {"query_neg_path", "Negative rail file of the query vector."},
      {"dim", "Vector length in trits. Must be a positive multiple of 64."},
      {"top_k", "Number of best matches to return. Defaults to 5."},
      {"delta_pos_path", "Positive rail file of a dense adapter delta."},
      {"delta_neg_path", "Negative rail file of a dense adapter delta."},
      {"delta_sbdr_path", "SBDR1 sparse adapter delta, used in place of dense delta files."},
      {"out_pos_path", "Output file for the adapted positive rail."},
      {"out_neg_path", "Output file for the adapted negative rail."},
      {"receipt_ref", "Only return the receipt with this receipt_canonfs_ref."},
      {"quarantine_ref", "Only return entries for this quarantine_canonfs_ref."},
      {"verdict", "Only return receipts with this verdict: Allow, Defer, or Deny."},
      {"trit", "Only return receipts with this trit: -1, 0, or +1."},
      {"status", "Only return quarantines in this resolution state."},
      {"limit", "Maximum number of entries per list. Omit for no limit."},
      {"paths", "File paths to evaluate without changing them."},
      {"commands", "Shell commands to evaluate without running them."},
  };
  return docs;
}

const DocTable& tool_param_docs() {
  static const DocTable docs = {
      {"t81.diff_check.max_flip_pct",
       "Maximum allowed percentage of flipped weights, from 0 to 100. Defaults to 1."},
      {"t81.adapter_apply.max_flip_pct",
       "Maximum allowed percentage of flipped weights, from 0 to 100. Defaults to 100."},
      {"t81.receipt_inspect.agent_id", "Only return receipts from this agent."},
      {"t81.policy_preflight.agent_id", "Agent that the elevation grant must be issued to."},
      {"t81.policy_preflight.ledger_dir",
       "Ledger holding the elevation grant. Defaults to .t81_receipt_ledger."},
      {"t81.tx_commit.ledger_dir",
       "Ledger holding the elevation grant. Defaults to .t81_receipt_ledger."},
      {"t81.tx_commit.agent_id", "Agent committing the change. Must match t81.tx_begin."},
      {"t81.tx_commit.canonfs_root", "Optional CanonFS store to verify before commit."},
      {"t81.tx_commit.bytecode_hex", "Hex-encoded TISC subgraph to verify and run before commit. "
                                     "Required when the policy lists required programs."},
      {"t81.ternaryos_shell.commands",
       "TernaryOS shell commands to run in order. See t81.ternaryos_commands."},
      {"t81.ternaryos_shell.session",
       "Name of a persistent session. Omit for a session that lasts one call."},
      {"t81.ternaryos_shell.keep_going", "Continue after a failed command. Defaults to false."},
  };
  return docs;
}

struct ToolHints {
  bool read_only;
  bool destructive;
  bool idempotent;
};

const std::unordered_map<std::string_view, ToolHints>& tool_hints() {
  static const ToolHints read_only{true, false, true};
  static const std::unordered_map<std::string_view, ToolHints> hints = {
      {"t81.policy_validate", read_only},
      {"t81.policy_test", read_only},
      {"t81.get_effective_policy", read_only},
      {"t81.gate_check", read_only},
      {"t81.canonfs_fsck", read_only},
      {"t81.determinism_hash", read_only},
      {"t81.session_bootstrap", read_only},
      {"t81.tx_begin", {false, false, false}},
      {"t81.tx_commit", {false, true, false}},
      {"t81.tx_abort", {false, false, false}},
      {"t81.verify_subgraph", read_only},
      {"t81.run_subgraph", {false, false, false}},
      {"t81.diff_check", read_only},
      {"t81.memory_search", read_only},
      {"t81.adapter_apply", {false, true, true}},
      {"t81.receipt_inspect", read_only},
      {"t81.policy_preflight", read_only},
      {"t81.ternaryos_commands", read_only},
      {"t81.ternaryos_shell", {false, true, false}},
  };
  return hints;
}

const char* json_bool(bool value) { return value ? "true" : "false"; }

}  // namespace

std::string annotate_tools_list_json(const std::string& tools_json) {
  constexpr std::string_view kTool = "{\"name\":\"";
  constexpr std::string_view kProps = "\"properties\":{";
  constexpr std::string_view kType = "\":{\"type\":";

  std::string out;
  out.reserve(tools_json.size() * 2);
  size_t pos = 0;
  while (true) {
    const size_t start = tools_json.find(kTool, pos);
    if (start == std::string::npos) {
      out.append(tools_json, pos, std::string::npos);
      return out;
    }
    const size_t name_begin = start + kTool.size();
    const size_t name_end = tools_json.find('"', name_begin);
    const std::string_view tool(tools_json.data() + name_begin, name_end - name_begin);
    out.append(tools_json, pos, start - pos);
    out.push_back('{');
    if (const auto hint = tool_hints().find(tool); hint != tool_hints().end()) {
      out += "\"annotations\":{\"readOnlyHint\":";
      out += json_bool(hint->second.read_only);
      out += ",\"destructiveHint\":";
      out += json_bool(hint->second.destructive);
      out += ",\"idempotentHint\":";
      out += json_bool(hint->second.idempotent);
      out += ",\"openWorldHint\":false},";
    }
    const size_t next = tools_json.find(kTool, name_end);
    const size_t end = next == std::string::npos ? tools_json.size() : next;
    size_t cursor = tools_json.find(kProps, name_end) + kProps.size();
    out.append(tools_json, start + 1, cursor - (start + 1));
    while (true) {
      const size_t type_at = tools_json.find(kType, cursor);
      if (type_at == std::string::npos || type_at >= end) break;
      const size_t key_begin = tools_json.rfind('"', type_at - 1) + 1;
      const std::string_view key(tools_json.data() + key_begin, type_at - key_begin);
      out.append(tools_json, cursor, type_at + 3 - cursor);
      cursor = type_at + 3;
      const std::string scoped = std::string(tool) + "." + std::string(key);
      std::string_view doc;
      if (const auto it = tool_param_docs().find(scoped); it != tool_param_docs().end()) {
        doc = it->second;
      } else if (const auto jt = param_docs().find(key); jt != param_docs().end()) {
        doc = jt->second;
      }
      if (!doc.empty()) {
        out += "\"description\":\"" + json_escape_mcp(doc) + "\",";
      }
    }
    out.append(tools_json, cursor, end - cursor);
    pos = end;
  }
}

const char* mcp_server_instructions() {
  return "T81 gates file changes with an Axion policy. Start with t81.session_bootstrap, then "
         "use t81.policy_preflight to check a path or command. To change a file, call "
         "t81.tx_begin with isolated=true, write to the returned staging_path, and call "
         "t81.tx_commit. Results carry a trit: +1 allow, 0 defer for human review, -1 deny. "
         "Read decision_reason on a defer or deny. Use t81.receipt_inspect to review signed "
         "receipts. All paths must stay inside the server root.";
}

}  // namespace t81::cli::mcp_detail
