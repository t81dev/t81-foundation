#pragma once

#include <functional>
#include <string>
#include <string_view>
#include <vector>

namespace t81::cli {

// Native in-process stdio JSON-RPC 2.0 / MCP server (`t81 mcp serve`).
// The `run_canonfs_fsck_json` callback invokes `canonfs fsck --verify-hashes --json`
// for a given canonfs_root and writes JSON to stdout, returning exit code.
int run_mcp_serve(const std::vector<std::string>& command_args,
                  const std::function<int(const std::string&)>& run_canonfs_fsck_json);

// Zero-I/O fuzz/unit entrypoint exercising MCP JSON-RPC parsing, typed argument
// extraction, glob path matching, and policy floor/advisory evaluation.
// Returns true iff `raw` parsed as a valid JSON value.
bool fuzz_mcp_jsonrpc_input(std::string_view raw);

// PreToolUse hook evaluator (`t81 hook eval --policy <apl> [--root <dir>] [--json|--text]
// [--trit-exit-codes]`). Reads JSON from stdin, evaluates file path and/or command against Axion
// .apl rules, emits `t81.hook-eval.v1`, and returns 0 (Allow) or 2 (Defer/Deny, fail-closed).
// With --trit-exit-codes, Deny returns 1.
int run_hook_eval_command(const std::vector<std::string>& command_args);

}  // namespace t81::cli
