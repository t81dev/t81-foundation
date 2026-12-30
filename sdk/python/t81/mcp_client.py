"""Zero-dependency stdio JSON-RPC 2.0 client for `t81 mcp serve`.

Provides a compact, fail-closed Python control-plane interface to the native
C++ T81 MCP server without requiring the compiled `_t81` Python extension.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
from typing import Any, Mapping, Sequence


class McpRpcError(RuntimeError):
    """Raised when the native T81 MCP server returns a JSON-RPC error or exits."""


class McpClient:
    """Context manager wrapping `t81 mcp serve --root <root>` over stdio.

    Pass ``ternaryos_policy`` to start the opt-in TernaryOS tools. The default
    server still exposes the 17 airlock tools.
    """

    def __init__(
        self,
        root: str | Path = ".",
        *,
        extra_roots: Sequence[str | Path] = (),
        binary: str | Path | None = None,
        compact: bool = True,
        ternaryos_policy: str | Path | None = None,
        ternaryos_agent: str | None = None,
    ) -> None:
        from . import cli_path

        self._binary = Path(binary) if binary is not None else cli_path()
        self._roots = [Path(root).resolve(), *(Path(r).resolve() for r in extra_roots)]
        self._compact = bool(compact)
        self._ternaryos_policy = None if ternaryos_policy is None else Path(ternaryos_policy)
        self._ternaryos_agent = ternaryos_agent
        self._proc: subprocess.Popen[str] | None = None
        self._req_id = 0

    @property
    def root(self) -> Path:
        return self._roots[0]

    def start(self) -> "McpClient":
        if self._proc is not None:
            return self
        cmd = [str(self._binary), "mcp", "serve"]
        for r in self._roots:
            cmd.extend(["--root", str(r)])
        if self._ternaryos_policy is not None:
            cmd.extend(["--ternaryos-policy", str(self._ternaryos_policy)])
            if self._ternaryos_agent:
                cmd.extend(["--ternaryos-agent", self._ternaryos_agent])
        self._proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        return self

    def close(self) -> None:
        if self._proc is None:
            return
        proc = self._proc
        self._proc = None
        try:
            if proc.stdin is not None:
                proc.stdin.close()
        finally:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
            if proc.stdout is not None:
                proc.stdout.close()
            if proc.stderr is not None:
                proc.stderr.close()

    def __enter__(self) -> "McpClient":
        return self.start()

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def _rpc(self, method: str, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
        if self._proc is None:
            self.start()
        assert self._proc is not None
        assert self._proc.stdin is not None and self._proc.stdout is not None
        self._req_id += 1
        req: dict[str, Any] = {"jsonrpc": "2.0", "id": self._req_id, "method": method}
        if params is not None:
            req["params"] = dict(params)
        self._proc.stdin.write(json.dumps(req) + "\n")
        self._proc.stdin.flush()
        line = self._proc.stdout.readline()
        if not line:
            stderr = self._proc.stderr.read() if self._proc.stderr is not None else ""
            raise McpRpcError(f"t81 mcp serve terminated unexpectedly: {stderr.strip()}")
        resp = json.loads(line)
        if "error" in resp:
            raise McpRpcError(f"JSON-RPC error {resp['error']}")
        return resp["result"]

    def initialize(self) -> dict[str, Any]:
        return self._rpc("initialize")

    def list_tools(self) -> list[dict[str, Any]]:
        return list(self._rpc("tools/list")["tools"])

    def call(
        self,
        name: str,
        arguments: Mapping[str, Any] | None = None,
        *,
        compact: bool | None = None,
    ) -> dict[str, Any]:
        """Invoke a native MCP tool and return its parsed `structured` dict."""
        args = dict(arguments) if arguments is not None else {}
        if "compact" not in args:
            args["compact"] = self._compact if compact is None else bool(compact)
        result = self._rpc("tools/call", {"name": name, "arguments": args})
        return dict(result["structured"])

    def session_bootstrap(self, repo_root: str | Path | None = None) -> dict[str, Any]:
        args: dict[str, Any] = {}
        if repo_root is not None:
            args["repo_root"] = str(repo_root)
        return self.call("t81.session_bootstrap", args)

    def policy_validate(self, policy_path: str | Path) -> dict[str, Any]:
        return self.call("t81.policy_validate", {"policy_path": str(policy_path)})

    def policy_preflight(
        self,
        policy_path: str | Path,
        paths: Sequence[str | Path] = (),
        *,
        commands: Sequence[str] = (),
    ) -> dict[str, Any]:
        args: dict[str, Any] = {"policy_path": str(policy_path)}
        if paths:
            args["paths"] = [str(p) for p in paths]
        if commands:
            args["commands"] = list(commands)
        return self.call("t81.policy_preflight", args)

    def tx_begin(
        self,
        *,
        backup_dir: str | Path,
        target_path: str | Path | None = None,
        target_paths: Sequence[str | Path] | None = None,
        agent_id: str = "python-sdk",
        isolated: bool = True,
    ) -> dict[str, Any]:
        args: dict[str, Any] = {
            "backup_dir": str(backup_dir),
            "agent_id": agent_id,
            "isolated": isolated,
        }
        if target_path is not None:
            args["target_path"] = str(target_path)
        if target_paths is not None:
            args["target_paths"] = [str(p) for p in target_paths]
        return self.call("t81.tx_begin", args)

    def tx_commit(
        self,
        *,
        tx_id: str,
        policy_path: str | Path,
        agent_id: str = "python-sdk",
        expected_read_hashes: Mapping[str, str] | None = None,
        justification: str | None = None,
        alternatives: Sequence[str] | None = None,
        **extra: Any,
    ) -> dict[str, Any]:
        args: dict[str, Any] = {
            "tx_id": tx_id,
            "policy_path": str(policy_path),
            "agent_id": agent_id,
            **extra,
        }
        if expected_read_hashes is not None:
            args["expected_read_hashes"] = dict(expected_read_hashes)
        if justification is not None:
            args["justification"] = justification
        if alternatives is not None:
            args["alternatives"] = list(alternatives)
        return self.call("t81.tx_commit", args)

    def tx_abort(self, tx_id: str) -> dict[str, Any]:
        return self.call("t81.tx_abort", {"tx_id": tx_id})

    def receipt_inspect(
        self,
        *,
        ledger_dir: str | Path | None = None,
        receipt_ref: str | None = None,
        quarantine_ref: str | None = None,
        agent_id: str | None = None,
        verdict: str | None = None,
        trit: int | None = None,
        status: str | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        args: dict[str, Any] = {}
        if ledger_dir is not None:
            args["ledger_dir"] = str(ledger_dir)
        if receipt_ref is not None:
            args["receipt_ref"] = receipt_ref
        if quarantine_ref is not None:
            args["quarantine_ref"] = quarantine_ref
        if agent_id is not None:
            args["agent_id"] = agent_id
        if verdict is not None:
            args["verdict"] = verdict
        if trit is not None:
            args["trit"] = int(trit)
        if status is not None:
            args["status"] = status
        if limit is not None:
            args["limit"] = int(limit)
        return self.call("t81.receipt_inspect", args)
