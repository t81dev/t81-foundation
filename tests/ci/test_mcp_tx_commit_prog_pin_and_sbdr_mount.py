#!/usr/bin/env python3
"""Regression tests for P1 (require-prog-sha3-512 policy pinning) and P2 (sbdr_path VM mount).

Verifies:
  1. When `axion_root.apl` includes `(require-axion-event (reason "require-prog-sha3-512:<sha>"))`,
     `t81.tx_commit` fails closed with `ERR_VM_PROGRAM_NOT_PINNED` if `bytecode_hex` is omitted
     or if a client supplies an unpinned dummy subgraph (`LoadImm; Halt`), auto-aborting isolated
     staging with zero live file mutation.
  2. When the pinned `bytecode_hex` is supplied, `t81.tx_commit` succeeds (`trit=+1`), returns
     `program_sha3_512`, and publishes atomically.
  3. When `sbdr_path` is passed to `t81.tx_commit`, its verified SHA3-512 digest is mounted into
     `prog.symbol_pool[0]`, enabling `WeightsLoad(r1, 1, 0) -> AxVerify(r2, 1, 0) -> LoadImm -> Halt`
     to execute end-to-end inside `tx_commit`'s ephemeral VM under `PolicyEngine` with
     `repeat_sha3_identical=True` and `dualrail_fallback_count=0`.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
T81_BIN = Path(os.environ.get("T81_BIN", str(ROOT / "build" / "t81")))

LIVE_BYTES = b'{"release":"1.0","channel":"stable"}\n'
CANDIDATE_BYTES = b'{"release":"1.1","channel":"stable"}\n'
APPROVED_SBDR = b"SBDR1\x00\x00\x00" + struct.pack("<QQQQ", 4, 1, 0b0101, 0b1010)


def _sha3_512(data: bytes) -> str:
    return "sha3-512:" + hashlib.sha3_512(data).hexdigest()


def _enc(op: int, a: int = 0, b: int = 0, c: int = 0) -> bytes:
    return struct.pack("<Biii", op, a, b, c)


class _McpClient:
    def __init__(self, root: Path) -> None:
        self._proc = subprocess.Popen(
            [str(T81_BIN), "mcp", "serve", "--root", str(root)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        self._rid = 0

    def call(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        assert self._proc.stdin is not None and self._proc.stdout is not None
        self._rid += 1
        req = {
            "jsonrpc": "2.0",
            "id": self._rid,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
        self._proc.stdin.write(json.dumps(req) + "\n")
        self._proc.stdin.flush()
        return json.loads(self._proc.stdout.readline())["result"]["structured"]

    def __enter__(self) -> "_McpClient":
        return self

    def __exit__(self, *_: Any) -> None:
        for s in (self._proc.stdin, self._proc.stdout, self._proc.stderr):
            if s:
                s.close()
        self._proc.wait(timeout=5)


class McpTxCommitHardeningTest(unittest.TestCase):
    def setUp(self) -> None:
        if not T81_BIN.is_file():
            self.skipTest(f"t81 binary not built at {T81_BIN}")

    def test_p1_require_prog_sha3_512_blocks_missing_and_dummy_bytecode(self) -> None:
        # Valid pure-compute subgraph (pinned) vs dummy LoadImm; Halt (unpinned)
        pinned_bc = (
            _enc(2, 0, 13, 0)
            + _enc(2, 1, 9, 0)
            + _enc(5, 2, 0, 1)
            + _enc(1, 0, 0, 0)
        ).hex()
        pinned_sha = _sha3_512(bytes.fromhex(pinned_bc))
        dummy_bc = (_enc(2, 0, 1, 0) + _enc(1, 0, 0, 0)).hex()

        with tempfile.TemporaryDirectory(prefix="t81-p1-prog-pin-") as td:
            ws = Path(td)
            bak = ws / "bak"
            bak.mkdir()
            live = ws / "manifest.json"
            live.write_bytes(LIVE_BYTES)
            pol = ws / "axion_root.apl"
            pol.write_text(
                "(policy\n"
                "  (tier 1)\n"
                f'  (allowed-tensor-hashes ["{_sha3_512(CANDIDATE_BYTES)}"])\n'
                f'  (require-axion-event (reason "require-prog-sha3-512:{pinned_sha}")))\n',
                encoding="utf-8",
            )
            os.chmod(pol, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
            try:
                with _McpClient(ws) as mcp:
                    # 1. Missing bytecode_hex -> denied
                    b0 = mcp.call(
                        "t81.tx_begin",
                        {"target_path": str(live), "backup_dir": str(bak), "agent_id": "a1", "isolated": True},
                    )
                    Path(b0["staging_path"]).write_bytes(CANDIDATE_BYTES)
                    c0 = mcp.call(
                        "t81.tx_commit",
                        {"tx_id": b0["tx_id"], "policy_path": str(pol), "agent_id": "a1", "auto_abort_on_deny": True},
                    )
                    self.assertFalse(c0["ok"])
                    self.assertEqual(c0["trit"], -1)
                    self.assertEqual(c0["code"], "ERR_VM_PROGRAM_NOT_PINNED")
                    self.assertTrue(c0["auto_aborted"])
                    self.assertEqual(live.read_bytes(), LIVE_BYTES)

                    # 2. Unpinned dummy bytecode -> denied
                    b1 = mcp.call(
                        "t81.tx_begin",
                        {"target_path": str(live), "backup_dir": str(bak), "agent_id": "a1", "isolated": True},
                    )
                    Path(b1["staging_path"]).write_bytes(CANDIDATE_BYTES)
                    c1 = mcp.call(
                        "t81.tx_commit",
                        {
                            "tx_id": b1["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "a1",
                            "bytecode_hex": dummy_bc,
                            "auto_abort_on_deny": True,
                        },
                    )
                    self.assertFalse(c1["ok"])
                    self.assertEqual(c1["trit"], -1)
                    self.assertEqual(c1["code"], "ERR_VM_PROGRAM_NOT_PINNED")
                    self.assertTrue(c1["auto_aborted"])
                    self.assertEqual(live.read_bytes(), LIVE_BYTES)

                    # 3. Pinned bytecode -> admitted and committed
                    b2 = mcp.call(
                        "t81.tx_begin",
                        {"target_path": str(live), "backup_dir": str(bak), "agent_id": "a1", "isolated": True},
                    )
                    Path(b2["staging_path"]).write_bytes(CANDIDATE_BYTES)
                    c2 = mcp.call(
                        "t81.tx_commit",
                        {
                            "tx_id": b2["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "a1",
                            "bytecode_hex": pinned_bc,
                            "auto_abort_on_deny": True,
                        },
                    )
                    self.assertTrue(c2["ok"], c2)
                    self.assertEqual(c2["trit"], 1)
                    self.assertEqual(c2["program_sha3_512"], pinned_sha)
                    self.assertIs(c2["repeat_sha3_identical"], True)
                    self.assertEqual(live.read_bytes(), CANDIDATE_BYTES)
            finally:
                os.chmod(pol, stat.S_IRUSR | stat.S_IWUSR)

    def test_p2_sbdr_mounted_into_tx_commit_vm_executes_weightsload_axverify(self) -> None:
        # WeightsLoad(r1, sym=1, 0) -> AxVerify(r2, reg=1, 0) -> LoadImm(r0, 15, 0) -> Halt
        bc = (
            _enc(72, 1, 1, 0)
            + _enc(24, 2, 1, 0)
            + _enc(2, 0, 15, 0)
            + _enc(1, 0, 0, 0)
        ).hex()
        prog_sha = _sha3_512(bytes.fromhex(bc))
        sbdr_sha = _sha3_512(APPROVED_SBDR)
        cand_sha = _sha3_512(CANDIDATE_BYTES)

        with tempfile.TemporaryDirectory(prefix="t81-p2-sbdr-mount-") as td:
            ws = Path(td)
            bak = ws / "bak"
            bak.mkdir()
            live = ws / "manifest.json"
            live.write_bytes(LIVE_BYTES)
            sbdr = ws / "adapter.sbdr"
            sbdr.write_bytes(APPROVED_SBDR)
            pol = ws / "axion_root.apl"
            pol.write_text(
                "(policy\n"
                "  (tier 1)\n"
                f'  (allowed-tensor-hashes ["{cand_sha}" "{sbdr_sha}"])\n'
                f'  (require-axion-event (reason "require-prog-sha3-512:{prog_sha}")))\n',
                encoding="utf-8",
            )
            os.chmod(pol, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
            try:
                with _McpClient(ws) as mcp:
                    b = mcp.call(
                        "t81.tx_begin",
                        {"target_path": str(live), "backup_dir": str(bak), "agent_id": "a2", "isolated": True},
                    )
                    Path(b["staging_path"]).write_bytes(CANDIDATE_BYTES)
                    c = mcp.call(
                        "t81.tx_commit",
                        {
                            "tx_id": b["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "a2",
                            "sbdr_path": str(sbdr),
                            "bytecode_hex": bc,
                            "auto_abort_on_deny": True,
                        },
                    )
                    self.assertTrue(c["ok"], c)
                    self.assertEqual(c["trit"], 1)
                    self.assertTrue(c["committed"])
                    self.assertEqual(c["program_sha3_512"], prog_sha)
                    self.assertIs(c["repeat_sha3_identical"], True)
                    self.assertEqual(c["dualrail_fallback_count"], 0)
                    self.assertEqual(c["dualrail_sparse128_blocks_skipped"], 3)
                    self.assertTrue(str(c["vm_execution_receipt"]).startswith("sha3-512:"))
                    self.assertEqual(live.read_bytes(), CANDIDATE_BYTES)
            finally:
                os.chmod(pol, stat.S_IRUSR | stat.S_IWUSR)


if __name__ == "__main__":
    unittest.main()
