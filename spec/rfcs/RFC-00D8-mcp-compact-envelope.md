# RFC-00D8: Compact Canonical MCP Error & State-Diff Envelope

* **RFC Number:** RFC-00D8
* **Title:** Compact Canonical MCP Error & State-Diff Envelope
* **Author:** T81 Control Plane & Systems Architecture
* **Status:** Accepted (Governed non-DCP; ratified 2026-12-08; verified across 17/17 native MCP tools, `test_native_mcp.py`, `5/5` MCP CTests, and `check_agent_synthesis_gate.py`)
* **Created:** November 2026
* **Accepted:** 2026-12-08
* **Category:** Standards Track / Control Plane Protocol

---

## 1. Abstract

This specification defines the normative wire-envelope, error-classification, opt-in compact framing, trap-diagnostic, and fail-closed policy-floor rules for T81's native stdio JSON-RPC 2.0 / Model Context Protocol (MCP) server (`t81 mcp serve`).

The contract eliminates 2× response token duplication for autonomous LLM callers, removes fragile substring-based `isError` inference, standardizes machine-readable error codes alongside structured `decision_reason` / `minimal_delta` explanations, and guarantees fail-closed policy-floor and atomic-write behavior across all 17 native MCP tools.

**Public API Impact:** Zero mutations to `include/t81/**/*.hpp` (`PUBLIC_API_LOCK.json` `3.0.0`) or frozen `TISC v1.9.0` opcodes.

---

## 2. Terminology and Conformance

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in RFC 2119.

### Non-Goals
This specification explicitly does NOT:
- Mutate the frozen C++ public headers (`include/t81/**/*.hpp`) or `TISC v1.9.0` opcode tables.
- Grant self-authorization or capability elevation authority to MCP callers (see draft `RFC-00D9`).
- Claim that transport framing or receipt integrity establishes the semantic truth of upstream inputs.

---

## 3. Normative Wire-Envelope & Error Contract

### 3.1 Canonical Error Codes & Explicit `isError`
1. Every error response emitted by `tools/call` MUST include a machine-stable `"code"` string field (e.g., `ERR_UNKNOWN_TOOL`, `ERR_MISSING_ARG`, `ERR_INVALID_ARG`, `ERR_IO`, `ERR_POLICY_PARSE`, `ERR_POLICY_DENY`, `ERR_TX_UNKNOWN`, `ERR_VM_TRAP`, `ERR_SUBGRAPH_REJECT`, `ERR_AXION_POLICY_IMMUTABLE`, `ERR_PATH_JAIL_VIOLATION`, `ERR_STALE_READ_SET`) while preserving existing `"error"` and `"verdict"` fields for backward compatibility.
2. The MCP result field `"isError"` MUST be derived from structured boolean outcome (`"ok": true` vs `"ok": false`) parsed from the structured response object, and MUST NOT rely on raw substring search against unparsed payload text.
3. Policy-gated denials and deferrals (`t81.tx_commit`, `t81.policy_preflight`, `t81 hook eval`) SHOULD include a `"decision_reason"` object containing `"fired_constraint"`, `"flippable"` (`true`/`false`), and `"minimal_delta"` (`"immutable_boundary"`, `"policy_rule"` with `"suggested_clause"`, `"policy_or_input_change"`, or `"none"`).

### 3.2 Opt-In Compact Response Mode
1. A caller MAY enable compact response framing per-request via `"compact": true` in tool arguments, or process-wide via `T81_MCP_COMPACT=1` (or `true`).
2. When compact mode is active:
   - `result.content[0].text` MUST be a short summary token: `"ok"` when `isError` is `false`, or `"err:<CODE>"` when `isError` is `true`.
   - `result.structured` MUST contain the complete, unescaped structured JSON object once.
3. When compact mode is inactive, `result.content[0].text` retains the JSON-serialized structured payload for backward compatibility with legacy MCP clients.

### 3.3 Structured Trap Diagnostics (`t81.run_subgraph`)
When `t81.run_subgraph` traps in `T81VM`, its structured response MUST include:
- `"trap_name"`: human-readable VM trap name (e.g., `"SecurityFault"`, `"BoundsFault"`).
- `"fault_pc"`: program counter at fault.
- `"last_axion_reason"`: the last entry of `vm->state().axion_log` (empty string if none).
- `"dualrail_fallback_count"` and `"execution_receipt"` for deterministic replay verification.

### 3.4 Fail-Closed Policy-Floor & Atomic Staging
1. Policy-floor resolution (`resolve_floor`) MUST match structured `(require-axion-event (reason "<prefix><mode>"))` clauses rather than raw substring search, and MUST default to `"fail-closed"` when no explicit clause matches. Comments or unparsed prose MUST NOT downgrade `"fail-closed"` to `"observe-only"`.
2. `t81.gate_check` MUST reject unknown `"mode"` values fail-closed with `code: "ERR_INVALID_ARG"`, `decision: "DENY"`, and `blocked: true`.
3. Transactional backup/staging writes (`t81.tx_begin`, `t81.tx_commit`, `t81.tx_abort`) MUST use atomic temporary-file write + rename (`write_file_bytes_atomic`) confined inside the configured `--root` `PathJail`.
4. `ScopedJsonParser` MUST preserve parsed JSON array elements (used by multi-file `target_paths`, `paths`, `commands`, and `agent_advisory.alternatives`).

---

## 4. Implementation & Verification Anchors

- **Implementation:**
  - `cli/cli/core/mcp_server.cpp` (17-tool JSON-RPC dispatcher, `t81.policy_preflight`, `t81.receipt_inspect`, `t81 hook eval`, `fuzz_mcp_jsonrpc_input`)
  - `cli/cli/core/mcp_internal/{mcp_json,mcp_io_jail,mcp_policy_eval,mcp_tisc_subgraph}.{hpp,cpp}`
  - `sdk/python/t81/mcp_client.py` (`t81.McpClient`, defaults to `compact=True`)
- **Automated Verification:**
  - `examples/research/agent-receipt-sidecar/test_native_mcp.py` (`17/17` tools, `45.0%` compact payload reduction, `ERR_INVALID_ARG` negative check, `trap_name`/`fault_pc`/`last_axion_reason` check, `PathJail` confinement check)
  - `scripts/ci/check_agent_synthesis_gate.py` (enforces 1:1 parity between `build_tools_list_json()`, tool handlers, and `test_native_mcp.py`)
  - CTest targets: `t81_mcp_jsonrpc_fuzz_smoke_test`, `t81_mcp_client_test`, `t81_kev_and_receipt_bundle_test`, `t81_mcp_tx_commit_prog_pin_and_sbdr_mount_test`, `t81_mcp_airlock_hardening_and_inspector_test`
