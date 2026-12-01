#!/usr/bin/env python3
"""End-to-end tests for MCP airlock hardening and Receipt & Airlock Inspector.

Covers:
  1. Path-scoped capability clauses in `.apl` (`allow-path:`, `defer-path:`, `deny-path:`)
     with fail-closed precedence (immutable root > deny > defer > allow > hash fallback).
  2. Signed Ed25519 RFC-00D4 forensic receipts sealed for -1 (Deny) and 0 (Defer), not just +1.
  3. Operational `trit = 0` Defer/Quarantine (`DEFER_ADVISORY_REVIEW`, `DEFER_POLICY_PATH_REVIEW`)
     freezing staged candidate bytes in CanonFS (`quarantine_canonfs_ref`) with zero orphans.
  4. Multi-file atomic transaction groups (`target_paths: [...]`) with all-or-nothing rollback
     and worst-verdict lattice aggregation across entries.
  5. Local-first Receipt & Airlock Inspector (`t81 receipt inspect` + `t81.inspector`),
     including quarantine extraction (`--dump-out`), offline bundle tamper rejection, and HTML output.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
T81_BIN = Path(os.environ.get("T81_BIN", str(ROOT / "build" / "t81")))

if str(ROOT / "ffi" / "python") not in sys.path:
    sys.path.insert(0, str(ROOT / "ffi" / "python"))


def _find_orphans(directory: Path) -> list[str]:
    return sorted(
        str(p.relative_to(directory))
        for p in directory.rglob("*")
        if ".stage" in p.name or ".bak" in p.name or p.name.endswith(".tmp")
    )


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


class McpAirlockHardeningAndInspectorTest(unittest.TestCase):
    def setUp(self) -> None:
        if not T81_BIN.is_file():
            self.skipTest(f"t81 binary not built at {T81_BIN}")

    def test_path_capabilities_signed_neg_zero_receipts_quarantine_and_inspector(self) -> None:
        with tempfile.TemporaryDirectory(prefix="t81-airlock-hardening-") as td:
            ws = Path(td)
            bak = ws / "bak"
            bak.mkdir()
            (ws / "src" / "secrets").mkdir(parents=True)
            (ws / "config").mkdir(parents=True)
            (ws / ".github" / "workflows").mkdir(parents=True)

            src_file = ws / "src" / "app.py"
            secret_file = ws / "src" / "secrets" / "key.py"
            cfg_file = ws / "config" / "prod.yaml"
            ci_file = ws / ".github" / "workflows" / "ci.yml"

            src_file.write_bytes(b"print('v0')\n")
            secret_file.write_bytes(b"SECRET = 'v0'\n")
            cfg_file.write_bytes(b"replicas: 1\n")
            ci_file.write_bytes(b"name: ci\n")

            pol = ws / "axion_root.apl"
            pol.write_text(
                "(policy\n"
                "  (tier 1)\n"
                '  (require-axion-event (reason "allow-path:src/**"))\n'
                '  (require-axion-event (reason "defer-path:config/**"))\n'
                '  (require-axion-event (reason "deny-path:.github/**"))\n'
                '  (require-axion-event (reason "deny-path:src/secrets/**"))\n'
                '  (require-axion-event (reason "defer-advisory:CVE-2026-4242")))\n',
                encoding="utf-8",
            )
            os.chmod(pol, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)

            try:
                with _McpClient(ws) as mcp:
                    # 1. gate_check reflects path-scoped tri-state rules
                    g_allow = mcp.call(
                        "t81.gate_check",
                        {"artifact_path": str(src_file), "policy_path": str(pol)},
                    )
                    self.assertTrue(g_allow["ok"], g_allow)
                    self.assertEqual(g_allow["trit"], 1)
                    self.assertEqual(g_allow["matched_path_rule"], "allow-path:src/**")

                    g_defer = mcp.call(
                        "t81.gate_check",
                        {"artifact_path": str(cfg_file), "policy_path": str(pol)},
                    )
                    self.assertFalse(g_defer["ok"])
                    self.assertEqual(g_defer["trit"], 0)
                    self.assertEqual(g_defer["code"], "DEFER_POLICY_PATH_REVIEW")

                    g_deny = mcp.call(
                        "t81.gate_check",
                        {"artifact_path": str(secret_file), "policy_path": str(pol)},
                    )
                    self.assertFalse(g_deny["ok"])
                    self.assertEqual(g_deny["trit"], -1)
                    self.assertEqual(g_deny["code"], "ERR_POLICY_PATH_DENIED")

                    # 2. +1 Allow novel bytes under src/** without pre-listed SHA3-512 hash
                    novel_src = b"print('novel agent patch v1')\n"
                    b_allow = mcp.call(
                        "t81.tx_begin",
                        {
                            "target_path": str(src_file),
                            "backup_dir": str(bak),
                            "agent_id": "coder-1",
                            "isolated": True,
                        },
                    )
                    Path(b_allow["staging_path"]).write_bytes(novel_src)
                    c_allow = mcp.call(
                        "t81.tx_commit",
                        {
                            "tx_id": b_allow["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "coder-1",
                        },
                    )
                    self.assertTrue(c_allow["ok"], c_allow)
                    self.assertEqual(c_allow["trit"], 1)
                    self.assertEqual(c_allow["verdict"], "Allow")
                    self.assertEqual(src_file.read_bytes(), novel_src)
                    self.assertEqual(len(c_allow["evidence_canonfs_ref"]), 64)

                    # 3. 0 Defer on config/** -> live untouched, 0 orphans, quarantined in CanonFS, signed 0 receipt
                    proposed_cfg = b"replicas: 99\n"
                    b_defer = mcp.call(
                        "t81.tx_begin",
                        {
                            "target_path": str(cfg_file),
                            "backup_dir": str(bak),
                            "agent_id": "coder-1",
                            "isolated": True,
                        },
                    )
                    Path(b_defer["staging_path"]).write_bytes(proposed_cfg)
                    c_defer = mcp.call(
                        "t81.tx_commit",
                        {
                            "tx_id": b_defer["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "coder-1",
                        },
                    )
                    self.assertFalse(c_defer["ok"])
                    self.assertEqual(c_defer["trit"], 0)
                    self.assertEqual(c_defer["verdict"], "Defer")
                    self.assertEqual(c_defer["code"], "DEFER_POLICY_PATH_REVIEW")
                    self.assertFalse(c_defer["committed"])
                    self.assertTrue(c_defer["auto_aborted"])
                    self.assertEqual(cfg_file.read_bytes(), b"replicas: 1\n")
                    self.assertEqual(len(c_defer["quarantine_canonfs_ref"]), 64)
                    self.assertEqual(len(c_defer["evidence_canonfs_ref"]), 64)
                    self.assertTrue(c_defer["ed25519_signature_b64"])
                    self.assertEqual(_find_orphans(ws), [])

                    # 4. Fixed DEFER_ADVISORY_REVIEW -> trit == 0 + quarantine + signed receipt
                    b_adv = mcp.call(
                        "t81.tx_begin",
                        {
                            "target_path": str(src_file),
                            "backup_dir": str(bak),
                            "agent_id": "coder-1",
                            "isolated": True,
                        },
                    )
                    Path(b_adv["staging_path"]).write_bytes(b"print('advisory-held')\n")
                    c_adv = mcp.call(
                        "t81.tx_commit",
                        {
                            "tx_id": b_adv["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "coder-1",
                            "advisory_id": "CVE-2026-4242",
                        },
                    )
                    self.assertFalse(c_adv["ok"])
                    self.assertEqual(c_adv["trit"], 0)
                    self.assertEqual(c_adv["code"], "DEFER_ADVISORY_REVIEW")
                    self.assertEqual(len(c_adv["quarantine_canonfs_ref"]), 64)
                    self.assertEqual(len(c_adv["evidence_canonfs_ref"]), 64)
                    self.assertEqual(src_file.read_bytes(), novel_src)

                    # 5. -1 Deny on .github/** -> live untouched, signed -1 receipt sealed in ledger
                    b_deny = mcp.call(
                        "t81.tx_begin",
                        {
                            "target_path": str(ci_file),
                            "backup_dir": str(bak),
                            "agent_id": "rogue-agent",
                            "isolated": True,
                        },
                    )
                    Path(b_deny["staging_path"]).write_bytes(b"name: pwned\n")
                    c_deny = mcp.call(
                        "t81.tx_commit",
                        {
                            "tx_id": b_deny["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "rogue-agent",
                        },
                    )
                    self.assertFalse(c_deny["ok"])
                    self.assertEqual(c_deny["trit"], -1)
                    self.assertEqual(c_deny["verdict"], "Deny")
                    self.assertEqual(c_deny["code"], "ERR_POLICY_PATH_DENIED")
                    self.assertEqual(ci_file.read_bytes(), b"name: ci\n")
                    self.assertEqual(len(c_deny["evidence_canonfs_ref"]), 64)
                    self.assertTrue(c_deny["ed25519_signature_b64"])
                    self.assertEqual(_find_orphans(ws), [])

                # 6. Export the -1 Deny receipt offline via `t81 receipt export`
                ledger_dir = ws / ".t81_receipt_ledger"
                deny_bundle = ws / "deny_bundle"
                exp_deny = subprocess.run(
                    [
                        str(T81_BIN),
                        "receipt",
                        "export",
                        "--receipt",
                        c_deny["evidence_canonfs_ref"],
                        "--ledger",
                        str(ledger_dir),
                        "--out",
                        str(deny_bundle),
                        "--json",
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                self.assertTrue(json.loads(exp_deny.stdout)["ed25519_verified"])

                # 7. Native `t81 receipt inspect` over the entire ledger
                insp = subprocess.run(
                    [
                        str(T81_BIN),
                        "receipt",
                        "inspect",
                        "--ledger",
                        str(ledger_dir),
                        "--json",
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                report = json.loads(insp.stdout)
                self.assertTrue(report["ok"], report)
                self.assertEqual(report["summary"]["total_receipts"], 4)
                self.assertEqual(report["summary"]["allow_count"], 1)
                self.assertEqual(report["summary"]["defer_count"], 2)
                self.assertEqual(report["summary"]["deny_count"], 1)
                self.assertEqual(report["summary"]["verified_signatures"], 4)
                self.assertEqual(report["summary"]["failed_signatures"], 0)
                self.assertEqual(report["summary"]["quarantine_count"], 2)

                # 8. Extract quarantined trit=0 payload for human review without touching live workspace
                dump_dir = ws / "quarantine_review"
                dump_proc = subprocess.run(
                    [
                        str(T81_BIN),
                        "receipt",
                        "inspect",
                        "--ledger",
                        str(ledger_dir),
                        "--quarantine",
                        c_defer["quarantine_canonfs_ref"],
                        "--dump-out",
                        str(dump_dir),
                        "--json",
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                dump_json = json.loads(dump_proc.stdout)
                self.assertTrue(dump_json["ok"], dump_json)
                self.assertEqual((dump_dir / "config" / "prod.yaml").read_bytes(), proposed_cfg)
                self.assertEqual(cfg_file.read_bytes(), b"replicas: 1\n")

                # 9. Python `t81.inspector` CLI + offline HTML report + offline bundle tamper check
                html_out = ws / "airlock_report.html"
                py_insp = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "t81.inspector",
                        "--cli",
                        str(T81_BIN),
                        "--ledger",
                        str(ledger_dir),
                        "--html",
                        str(html_out),
                        "--json",
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                    env={**os.environ, "PYTHONPATH": str(ROOT / "ffi" / "python")},
                )
                py_report = json.loads(py_insp.stdout)
                self.assertTrue(py_report["ok"])
                html_text = html_out.read_text(encoding="utf-8")
                self.assertIn("T81 Receipt &amp; Airlock Inspector", html_text)
                self.assertIn("DEFER_POLICY_PATH_REVIEW", html_text)
                self.assertIn("ERR_POLICY_PATH_DENIED", html_text)
                self.assertIn("config/prod.yaml", html_text)

                # Offline bundle inspect passes cleanly
                b_ok = subprocess.run(
                    [
                        str(T81_BIN),
                        "receipt",
                        "inspect",
                        "--bundle",
                        str(deny_bundle),
                        "--json",
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                b_ok_json = json.loads(b_ok.stdout)
                self.assertTrue(b_ok_json["ok"])
                self.assertEqual(b_ok_json["receipts"][0]["trit"], -1)
                self.assertEqual(b_ok_json["receipts"][0]["code"], "ERR_POLICY_PATH_DENIED")

                # 1-byte tamper in exported bundle fails closed
                raw_path = deny_bundle / "receipt_raw.json"
                raw_bytes = bytearray(raw_path.read_bytes())
                raw_bytes[-2] ^= 0x01
                raw_path.write_bytes(bytes(raw_bytes))
                b_tamper = subprocess.run(
                    [
                        str(T81_BIN),
                        "receipt",
                        "inspect",
                        "--bundle",
                        str(deny_bundle),
                        "--json",
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertNotEqual(b_tamper.returncode, 0)
                self.assertFalse(json.loads(b_tamper.stdout)["ok"])
            finally:
                os.chmod(pol, stat.S_IRUSR | stat.S_IWUSR)

    def test_multifile_transaction_groups_all_or_nothing(self) -> None:
        with tempfile.TemporaryDirectory(prefix="t81-tx-group-") as td:
            ws = Path(td)
            bak = ws / "bak"
            bak.mkdir()
            (ws / "src").mkdir()
            (ws / "config").mkdir()
            (ws / ".github").mkdir()

            f_a = ws / "src" / "a.py"
            f_b = ws / "src" / "b.py"
            f_cfg = ws / "config" / "settings.json"
            f_gh = ws / ".github" / "CODEOWNERS"

            f_a.write_bytes(b"A = 0\n")
            f_b.write_bytes(b"B = 0\n")
            f_cfg.write_bytes(b'{"safe": true}\n')
            f_gh.write_bytes(b"* @t81dev\n")

            pol = ws / "axion_root.apl"
            pol.write_text(
                "(policy\n"
                "  (tier 1)\n"
                '  (require-axion-event (reason "allow-path:src/**"))\n'
                '  (require-axion-event (reason "defer-path:config/**"))\n'
                '  (require-axion-event (reason "deny-path:.github/**")))\n',
                encoding="utf-8",
            )
            os.chmod(pol, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)

            try:
                with _McpClient(ws) as mcp:
                    # 1. Mixed group (src/a.py allow + .github/CODEOWNERS deny) -> all-or-nothing -1
                    g1 = mcp.call(
                        "t81.tx_begin",
                        {
                            "target_paths": [str(f_a), str(f_gh)],
                            "backup_dir": str(bak),
                            "agent_id": "group-agent",
                            "isolated": True,
                        },
                    )
                    self.assertTrue(g1["ok"], g1)
                    self.assertTrue(g1["group"])
                    self.assertEqual(g1["file_count"], 2)
                    Path(g1["entries"][0]["staging_path"]).write_bytes(b"A = 1\n")
                    Path(g1["entries"][1]["staging_path"]).write_bytes(b"* @attacker\n")
                    c1 = mcp.call(
                        "t81.tx_commit",
                        {
                            "tx_id": g1["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "group-agent",
                        },
                    )
                    self.assertFalse(c1["ok"])
                    self.assertEqual(c1["trit"], -1)
                    self.assertEqual(c1["code"], "ERR_POLICY_PATH_DENIED")
                    self.assertTrue(c1["group"])
                    self.assertEqual(f_a.read_bytes(), b"A = 0\n")
                    self.assertEqual(f_gh.read_bytes(), b"* @t81dev\n")
                    self.assertEqual(_find_orphans(ws), [])

                    # 2. Mixed group (src/a.py allow + config/settings.json defer) -> all-or-nothing 0 + quarantine
                    g2 = mcp.call(
                        "t81.tx_begin",
                        {
                            "target_paths": [str(f_a), str(f_cfg)],
                            "backup_dir": str(bak),
                            "agent_id": "group-agent",
                            "isolated": True,
                        },
                    )
                    Path(g2["entries"][0]["staging_path"]).write_bytes(b"A = 2\n")
                    Path(g2["entries"][1]["staging_path"]).write_bytes(b'{"safe": false}\n')
                    c2 = mcp.call(
                        "t81.tx_commit",
                        {
                            "tx_id": g2["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "group-agent",
                        },
                    )
                    self.assertFalse(c2["ok"])
                    self.assertEqual(c2["trit"], 0)
                    self.assertEqual(c2["code"], "DEFER_POLICY_PATH_REVIEW")
                    self.assertEqual(len(c2["quarantine_canonfs_ref"]), 64)
                    self.assertEqual(f_a.read_bytes(), b"A = 0\n")
                    self.assertEqual(f_cfg.read_bytes(), b'{"safe": true}\n')
                    self.assertEqual(_find_orphans(ws), [])

                    # 3. All-admitted group (src/a.py + src/b.py) -> atomic +1 commit
                    g3 = mcp.call(
                        "t81.tx_begin",
                        {
                            "target_paths": [str(f_a), str(f_b)],
                            "backup_dir": str(bak),
                            "agent_id": "group-agent",
                            "isolated": True,
                        },
                    )
                    Path(g3["entries"][0]["staging_path"]).write_bytes(b"A = 42\n")
                    Path(g3["entries"][1]["staging_path"]).write_bytes(b"B = 99\n")
                    c3 = mcp.call(
                        "t81.tx_commit",
                        {
                            "tx_id": g3["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "group-agent",
                        },
                    )
                    self.assertTrue(c3["ok"], c3)
                    self.assertEqual(c3["trit"], 1)
                    self.assertTrue(c3["group"])
                    self.assertEqual(c3["file_count"], 2)
                    self.assertEqual(c3["committed_paths"], ["src/a.py", "src/b.py"])
                    self.assertEqual(f_a.read_bytes(), b"A = 42\n")
                    self.assertEqual(f_b.read_bytes(), b"B = 99\n")
                    self.assertEqual(_find_orphans(ws), [])

                    # 4. Explicit tx_abort on multi-file group cleans up all entries with 0 orphans
                    g4 = mcp.call(
                        "t81.tx_begin",
                        {
                            "target_paths": [str(f_a), str(f_b)],
                            "backup_dir": str(bak),
                            "agent_id": "group-agent",
                            "isolated": True,
                        },
                    )
                    ab4 = mcp.call("t81.tx_abort", {"tx_id": g4["tx_id"]})
                    self.assertTrue(ab4["ok"], ab4)
                    self.assertTrue(ab4["aborted"])
                    self.assertTrue(ab4["group"])
                    self.assertEqual(ab4["file_count"], 2)
                    self.assertEqual(_find_orphans(ws), [])

                    # 5. Duplicate paths in group rejected fail-closed with 0 orphans
                    g_dup = mcp.call(
                        "t81.tx_begin",
                        {
                            "target_paths": [str(f_a), str(f_a)],
                            "backup_dir": str(bak),
                            "agent_id": "group-agent",
                            "isolated": True,
                        },
                    )
                    self.assertFalse(g_dup["ok"])
                    self.assertEqual(g_dup["code"], "ERR_DUPLICATE_TX_TARGET")
                    self.assertEqual(_find_orphans(ws), [])
            finally:
                os.chmod(pol, stat.S_IRUSR | stat.S_IWUSR)

    def test_hardening_regressions(self) -> None:
        with tempfile.TemporaryDirectory(prefix="t81-airlock-regressions-") as td:
            ws = Path(td)
            bak = ws / "bak"
            bak.mkdir()
            (ws / "config").mkdir()
            (ws / ".github").mkdir()

            cfg_file = ws / "config" / "prod.yaml"
            ci_file = ws / ".github" / "ci.yml"
            cfg_file.write_bytes(b"replicas: 1\n")
            ci_file.write_bytes(b"name: ci\n")

            pol = ws / "axion_root.apl"
            pol.write_text(
                "(policy\n"
                "  (tier 1)\n"
                '  (require-axion-event (reason "defer-path:config/**"))\n'
                '  (require-axion-event (reason "deny-path:.github/**"))\n'
                '  (require-axion-event (reason "defer-advisory:CVE-2026-4242")))\n',
                encoding="utf-8",
            )
            os.chmod(pol, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)

            try:
                with _McpClient(ws) as mcp:
                    # 1. deny-path must beat defer-advisory in both gate_check and tx_commit
                    g_prec = mcp.call(
                        "t81.gate_check",
                        {
                            "artifact_path": str(ci_file),
                            "policy_path": str(pol),
                            "advisory_id": "CVE-2026-4242",
                        },
                    )
                    self.assertFalse(g_prec["ok"])
                    self.assertEqual(g_prec["trit"], -1)
                    self.assertEqual(g_prec["code"], "ERR_POLICY_PATH_DENIED")

                    b_prec = mcp.call(
                        "t81.tx_begin",
                        {
                            "target_path": str(ci_file),
                            "backup_dir": str(bak),
                            "agent_id": "prec-agent",
                            "isolated": True,
                        },
                    )
                    Path(b_prec["staging_path"]).write_bytes(b"name: hijacked\n")
                    c_prec = mcp.call(
                        "t81.tx_commit",
                        {
                            "tx_id": b_prec["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "prec-agent",
                            "advisory_id": "CVE-2026-4242",
                        },
                    )
                    self.assertFalse(c_prec["ok"])
                    self.assertEqual(c_prec["trit"], -1)
                    self.assertEqual(c_prec["code"], "ERR_POLICY_PATH_DENIED")
                    self.assertEqual(ci_file.read_bytes(), b"name: ci\n")

                    # Create a valid quarantine entry for dump-out confinement checks
                    b_q = mcp.call(
                        "t81.tx_begin",
                        {
                            "target_path": str(cfg_file),
                            "backup_dir": str(bak),
                            "agent_id": "q-agent",
                            "isolated": True,
                        },
                    )
                    Path(b_q["staging_path"]).write_bytes(b"replicas: 7\n")
                    c_q = mcp.call(
                        "t81.tx_commit",
                        {
                            "tx_id": b_q["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "q-agent",
                        },
                    )
                    self.assertEqual(c_q["trit"], 0)
                    qref = c_q["quarantine_canonfs_ref"]
                    self.assertEqual(len(qref), 64)

                ledger_dir = ws / ".t81_receipt_ledger"

                # 2. --dump-out must reject symlink escape without overwriting external files
                outside_dir = ws / "outside"
                outside_dir.mkdir()
                outside_sentinel = outside_dir / "prod.yaml"
                outside_sentinel.write_bytes(b"SENTINEL\n")
                symlink_dump = ws / "dump_symlink_escape"
                symlink_dump.mkdir()
                try:
                    os.symlink(outside_dir, symlink_dump / "config", target_is_directory=True)
                    symlink_created = True
                except OSError:
                    symlink_created = False
                if symlink_created:
                    esc = subprocess.run(
                        [
                            str(T81_BIN),
                            "receipt",
                            "inspect",
                            "--ledger",
                            str(ledger_dir),
                            "--quarantine",
                            qref,
                            "--dump-out",
                            str(symlink_dump),
                            "--json",
                        ],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertNotEqual(esc.returncode, 0)
                    esc_json = json.loads(esc.stdout)
                    self.assertFalse(esc_json["ok"])
                    self.assertEqual(outside_sentinel.read_bytes(), b"SENTINEL\n")

                # 3. Unreadable objects directory must fail closed (not ok:true with 0 receipts)
                if os.name == "posix" and hasattr(os, "geteuid") and os.geteuid() != 0:
                    obj_dir = ledger_dir / "objects"
                    orig_mode = stat.S_IMODE(obj_dir.stat().st_mode)
                    try:
                        os.chmod(obj_dir, 0)
                        unreadable = subprocess.run(
                            [
                                str(T81_BIN),
                                "receipt",
                                "inspect",
                                "--ledger",
                                str(ledger_dir),
                                "--json",
                            ],
                            capture_output=True,
                            text=True,
                            check=False,
                        )
                        self.assertNotEqual(unreadable.returncode, 0)
                        self.assertFalse(json.loads(unreadable.stdout)["ok"])
                    finally:
                        os.chmod(obj_dir, orig_mode)

                # 4. Quarantine persistence failure must surface error and retain staging copy
                ws_ro = ws / "blocked_ledger_ws"
                ws_ro.mkdir()
                (ws_ro / "bak").mkdir()
                (ws_ro / "config").mkdir()
                cfg2 = ws_ro / "config" / "prod.yaml"
                cfg2.write_bytes(b"replicas: 2\n")
                pol2 = ws_ro / "axion_root.apl"
                pol2.write_text(
                    '(policy (tier 1) (require-axion-event (reason "defer-path:config/**")))\n',
                    encoding="utf-8",
                )
                # Block ledger creation deterministically on all platforms via a regular file
                (ws_ro / ".t81_receipt_ledger").write_bytes(b"not-a-directory\n")
                with _McpClient(ws_ro) as mcp2:
                    b_fail = mcp2.call(
                        "t81.tx_begin",
                        {
                            "target_path": str(cfg2),
                            "backup_dir": str(ws_ro / "bak"),
                            "agent_id": "persist-agent",
                            "isolated": True,
                        },
                    )
                    staging_p = Path(b_fail["staging_path"])
                    staging_p.write_bytes(b"replicas: 42\n")
                    c_fail = mcp2.call(
                        "t81.tx_commit",
                        {
                            "tx_id": b_fail["tx_id"],
                            "policy_path": str(pol2),
                            "agent_id": "persist-agent",
                        },
                    )
                    self.assertFalse(c_fail["ok"])
                    self.assertEqual(c_fail["trit"], -1)
                    self.assertEqual(c_fail["code"], "ERR_QUARANTINE_PERSIST_FAILED")
                    self.assertFalse(c_fail["auto_aborted"])
                    self.assertNotIn("quarantine_canonfs_ref", c_fail)
                    self.assertTrue(staging_p.is_file())
                    self.assertEqual(staging_p.read_bytes(), b"replicas: 42\n")
                    self.assertEqual(cfg2.read_bytes(), b"replicas: 2\n")
                    ab_fail = mcp2.call("t81.tx_abort", {"tx_id": b_fail["tx_id"]})
                    self.assertTrue(ab_fail["ok"], ab_fail)
                    self.assertEqual(_find_orphans(ws_ro), [])
            finally:
                os.chmod(pol, stat.S_IRUSR | stat.S_IWUSR)

    def test_domain_separation_duplicate_keys_precedence_and_jail_regressions(self) -> None:
        with tempfile.TemporaryDirectory(prefix="t81-airlock-domain-sep-") as td:
            ws = Path(td)
            bak = ws / "bak"
            bak.mkdir()
            (ws / "src").mkdir()
            # Use braces in directory name on POSIX; Windows allows `{` and `}` on NTFS too.
            brace_dir = ws / "config" / "routes" / "{id}"
            brace_dir.mkdir(parents=True)
            (ws / ".github").mkdir()

            src_file = ws / "src" / "app.py"
            tricky_cfg = brace_dir / "schema.json"
            ci_file = ws / ".github" / "ci.yml"
            src_file.write_bytes(b"X = 0\n")
            tricky_cfg.write_bytes(b"{}\n")
            ci_file.write_bytes(b"name: ci\n")

            # Valid LoadImm(r0, 7) -> WeightsLoad(r1, sym=1) -> AxVerify(r2, reg=1) -> Halt
            enc = lambda op, a=0, b=0, c=0: struct.pack("<Biii", op, a, b, c)
            valid_sbdr = b"SBDR1\x00\x00\x00" + struct.pack("<QQQQ", 4, 1, 0b0101, 0b1010)
            bad_1d_sbdr = b"SBDR1\x00\x00\x00" + struct.pack("<QQQQ", 4, 1, 0b1111, 0b0001)
            bc_weights = (enc(72, 1, 1, 0) + enc(24, 2, 1, 0) + enc(2, 0, 7, 0) + enc(1, 0, 0, 0)).hex()
            prog_sha = "sha3-512:" + hashlib.sha3_512(bytes.fromhex(bc_weights)).hexdigest()
            valid_sbdr_sha = "sha3-512:" + hashlib.sha3_512(valid_sbdr).hexdigest()
            bad_sbdr_sha = "sha3-512:" + hashlib.sha3_512(bad_1d_sbdr).hexdigest()

            pol = ws / "axion_root.apl"
            pol.write_text(
                "(policy\n"
                "  (tier 1)\n"
                f'  (allowed-tensor-hashes ["{valid_sbdr_sha}" "{bad_sbdr_sha}"])\n'
                '  (require-axion-event (reason "allow-path:src/**"))\n'
                '  (require-axion-event (reason "defer-path:config/**"))\n'
                '  (require-axion-event (reason "deny-path:.github/**")))\n',
                encoding="utf-8",
            )
            os.chmod(pol, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)

            # Candidate payload deliberately embeds receipt + quarantine schema markers to attempt ledger poisoning
            poison_payload = (
                b'{"note":"doc mentioning \\"schema\\":\\"t81.provider.evidence.v1\\"",'
                b'"spoof":{"schema":"t81.quarantine.v1","entries":[{"relative_path":"pwned.txt"}]}}\n'
            )

            try:
                with _McpClient(ws) as mcp:
                    # 1. hybrid_verdict_trit=0 must NOT downgrade a hard -1 deny-path
                    b_hyb = mcp.call(
                        "t81.tx_begin",
                        {
                            "target_path": str(ci_file),
                            "backup_dir": str(bak),
                            "agent_id": "hyb-agent",
                            "isolated": True,
                        },
                    )
                    Path(b_hyb["staging_path"]).write_bytes(b"name: bypassed\n")
                    c_hyb = mcp.call(
                        "t81.tx_commit",
                        {
                            "tx_id": b_hyb["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "hyb-agent",
                            "source_plane": "hybrid",
                            "target_plane": "deterministic",
                            "transition_kind": "transition_path",
                            "hybrid_reconciled": True,
                            "hybrid_verdict_trit": 0,
                        },
                    )
                    self.assertFalse(c_hyb["ok"])
                    self.assertEqual(c_hyb["trit"], -1, c_hyb)
                    self.assertEqual(c_hyb["code"], "ERR_POLICY_PATH_DENIED")
                    self.assertNotIn("quarantine_canonfs_ref", c_hyb)

                    # 2. 1D SBDR1 with overlapping (P & N != 0) active rails must be rejected
                    bad_sbdr_file = ws / "bad_1d.sbdr"
                    bad_sbdr_file.write_bytes(bad_1d_sbdr)
                    b_sbdr = mcp.call(
                        "t81.tx_begin",
                        {
                            "target_path": str(src_file),
                            "backup_dir": str(bak),
                            "agent_id": "sbdr-agent",
                            "isolated": True,
                        },
                    )
                    Path(b_sbdr["staging_path"]).write_bytes(b"X = 1\n")
                    c_sbdr = mcp.call(
                        "t81.tx_commit",
                        {
                            "tx_id": b_sbdr["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "sbdr-agent",
                            "sbdr_path": str(bad_sbdr_file),
                        },
                    )
                    self.assertFalse(c_sbdr["ok"])
                    self.assertEqual(c_sbdr["trit"], -1)
                    self.assertEqual(c_sbdr["code"], "ERR_SBDR1T2D_INVALID")

                    # 3. Symlink .t81_canonfs escaping --root must fail closed when canonfs_root is omitted
                    valid_sbdr_file = ws / "ok_1d.sbdr"
                    valid_sbdr_file.write_bytes(valid_sbdr)
                    outside_canon = Path(td).parent / f"t81-outside-canon-{os.getpid()}"
                    outside_canon.mkdir(exist_ok=True)
                    canon_link = ws / ".t81_canonfs"
                    symlink_ok = False
                    try:
                        os.symlink(outside_canon, canon_link, target_is_directory=True)
                        symlink_ok = True
                    except OSError:
                        symlink_ok = False
                    try:
                        if symlink_ok:
                            b_sym = mcp.call(
                                "t81.tx_begin",
                                {
                                    "target_path": str(src_file),
                                    "backup_dir": str(bak),
                                    "agent_id": "sym-agent",
                                    "isolated": True,
                                },
                            )
                            Path(b_sym["staging_path"]).write_bytes(b"X = 2\n")
                            c_sym = mcp.call(
                                "t81.tx_commit",
                                {
                                    "tx_id": b_sym["tx_id"],
                                    "policy_path": str(pol),
                                    "agent_id": "sym-agent",
                                    "sbdr_path": str(valid_sbdr_file),
                                    "bytecode_hex": bc_weights,
                                },
                            )
                            self.assertFalse(c_sym["ok"])
                            self.assertEqual(c_sym["trit"], -1, c_sym)
                            self.assertEqual(c_sym["code"], "ERR_CANONFS_OUTSIDE_ROOT")
                    finally:
                        if canon_link.is_symlink():
                            canon_link.unlink()
                        if outside_canon.exists():
                            outside_canon.rmdir()

                    # 4. Quarantine candidate containing schema strings & `{id}` path does NOT poison ledger
                    b_p = mcp.call(
                        "t81.tx_begin",
                        {
                            "target_path": str(tricky_cfg),
                            "backup_dir": str(bak),
                            "agent_id": "poison-test",
                            "isolated": True,
                        },
                    )
                    Path(b_p["staging_path"]).write_bytes(poison_payload)
                    c_p = mcp.call(
                        "t81.tx_commit",
                        {
                            "tx_id": b_p["tx_id"],
                            "policy_path": str(pol),
                            "agent_id": "poison-test",
                        },
                    )
                    self.assertEqual(c_p["trit"], 0, c_p)
                    qref = c_p["quarantine_canonfs_ref"]
                    rref = c_p["evidence_canonfs_ref"]

                ledger_dir = ws / ".t81_receipt_ledger"
                insp_ok = subprocess.run(
                    [str(T81_BIN), "receipt", "inspect", "--ledger", str(ledger_dir), "--json"],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                rep_ok = json.loads(insp_ok.stdout)
                self.assertTrue(rep_ok["ok"], rep_ok)
                self.assertEqual(rep_ok["summary"]["failed_signatures"], 0)
                self.assertEqual(rep_ok["summary"]["quarantine_count"], 1)

                dump_out = ws / "dump_braces"
                dump_ok = subprocess.run(
                    [
                        str(T81_BIN),
                        "receipt",
                        "inspect",
                        "--ledger",
                        str(ledger_dir),
                        "--quarantine",
                        qref,
                        "--dump-out",
                        str(dump_out),
                        "--json",
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                self.assertTrue(json.loads(dump_ok.stdout)["ok"])
                self.assertEqual(
                    (dump_out / "config" / "routes" / "{id}" / "schema.json").read_bytes(),
                    poison_payload,
                )

                # 5. Duplicate JSON keys inside an exported bundle must fail closed even with valid SHA3 manifest
                dup_bundle = ws / "dup_bundle"
                subprocess.run(
                    [
                        str(T81_BIN),
                        "receipt",
                        "export",
                        "--receipt",
                        rref,
                        "--ledger",
                        str(ledger_dir),
                        "--out",
                        str(dup_bundle),
                        "--json",
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                b_json_path = dup_bundle / "bundle.json"
                r_raw_bytes = (dup_bundle / "receipt_raw.json").read_bytes()
                orig_bundle_txt = b_json_path.read_text(encoding="utf-8")
                dup_bundle_txt = orig_bundle_txt.replace(
                    '"ed25519_verified":true,',
                    '"ed25519_verified":true,"ed25519_verified":false,',
                    1,
                )
                self.assertNotEqual(orig_bundle_txt, dup_bundle_txt)
                b_json_path.write_text(dup_bundle_txt, encoding="utf-8")
                b_sha = "sha3-512:" + hashlib.sha3_512(dup_bundle_txt.encode("utf-8")).hexdigest()
                r_sha = "sha3-512:" + hashlib.sha3_512(r_raw_bytes).hexdigest()
                (dup_bundle / "manifest.sha3-512").write_text(
                    f"{b_sha}  bundle.json\n{r_sha}  receipt_raw.json\n",
                    encoding="utf-8",
                )
                dup_chk = subprocess.run(
                    [str(T81_BIN), "receipt", "inspect", "--bundle", str(dup_bundle), "--json"],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertNotEqual(dup_chk.returncode, 0)
                self.assertFalse(json.loads(dup_chk.stdout)["ok"])

                # 6. Unauthenticated t81.quarantine.v1 object injected into ledger/objects must fail closed
                rogue_manifest = ws / "rogue_quarantine.json"
                rogue_manifest.write_text(
                    '{"schema":"t81.quarantine.v1","tx_id":"tx-rogue","agent_id":"mallory","code":"SPOOF","entries":[]}',
                    encoding="utf-8",
                )
                subprocess.run(
                    [
                        str(T81_BIN),
                        "canonfs",
                        "put-file",
                        str(rogue_manifest),
                        "--canonfs-root",
                        str(ledger_dir),
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                rogue_dump = ws / "rogue_dump"
                rogue_chk = subprocess.run(
                    [
                        str(T81_BIN),
                        "receipt",
                        "inspect",
                        "--ledger",
                        str(ledger_dir),
                        "--dump-out",
                        str(rogue_dump),
                        "--json",
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertNotEqual(rogue_chk.returncode, 0)
                rogue_rep = json.loads(rogue_chk.stdout)
                self.assertFalse(rogue_rep["ok"])
                self.assertGreaterEqual(rogue_rep["summary"]["tamper_errors"], 1)
                self.assertFalse(rogue_dump.exists())
            finally:
                os.chmod(pol, stat.S_IRUSR | stat.S_IWUSR)


if __name__ == "__main__":
    unittest.main()
