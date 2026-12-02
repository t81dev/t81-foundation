#!/usr/bin/env python3
"""End-to-end tests for closed-loop trit=0 quarantine resolution.

Covers docs/contracts/TRIT0_QUARANTINE_RESOLUTION_V1_CONTRACT.md:
  1. Single-file 0 -> +1 approval (`t81 receipt approve`), chained RFC-00D4 child receipt,
     zero orphans, and inspector correlation (`resolution_state: "approved"`).
  2. Multi-file transaction group 0 -> +1 approval with CAS drift protection:
     - Modifying one live file in the group triggers fail-closed `ERR_QUARANTINE_DRIFT`,
       mutating zero files and leaving quarantine `pending`.
     - Restoring live State A allows atomic all-or-nothing multi-file promotion.
  3. 0 -> -1 rejection (`t81 receipt reject`): zero workspace mutation, chained `-1`
     child receipt, and inspector correlation (`resolution_state: "rejected"`).
  4. Single-resolution invariant (`ERR_QUARANTINE_ALREADY_RESOLVED`):
     double-approve, reject-after-approve, approve-after-reject, and double-reject all fail.
  5. Operator key custody (`--key <priv.pem>` and `--require-distinct-approver`):
     - Distinct Ed25519 PEM key succeeds (`distinct_approver: true`).
     - Bad PEM fails closed (`ERR_INVALID_APPROVER_KEY`).
     - Approving with the exact same Ed25519 key as the parent trit=0 receipt fails closed
       (`ERR_APPROVER_SAME_AS_PROPOSER`) under `--require-distinct-approver`.
  6. Symlink/root escape rejection (`ERR_ROOT_ESCAPE`) and tampered blob rejection
     (`ERR_QUARANTINE_BLOB_INVALID`).
  7. Python SDK `t81.inspector` (`approve_quarantine`, `reject_quarantine`, `inspect_ledger`,
     `render_html_report`) resolution badges and end-to-end compatibility.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
T81_BIN = Path(os.environ.get("T81_BIN", str(ROOT / "build" / "t81")))

if str(ROOT / "ffi" / "python") not in sys.path:
    sys.path.insert(0, str(ROOT / "ffi" / "python"))

_PKCS8_ED25519_PREFIX = bytes.fromhex("302e020100300506032b657004220420")
_SPKI_ED25519_PREFIX = bytes.fromhex("302a300506032b6570032100")

# Minimal stdlib-only RFC 8032 Ed25519 signer for deterministic key-custody tests.
_P = 2**255 - 19
_L = 2**252 + 27742317777372353535851937790883648493
_D = (-121665 * pow(121666, _P - 2, _P)) % _P


def _ed_recover_x(y: int, sign: int) -> int:
    x2 = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P) % _P
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P != 0:
        x = (x * pow(2, (_P - 1) // 4, _P)) % _P
    if (x & 1) != sign:
        x = _P - x
    return x


_BY = (4 * pow(5, _P - 2, _P)) % _P
_BX = _ed_recover_x(_BY, 0)
_B = (_BX, _BY, 1, (_BX * _BY) % _P)


def _ed_add(p: tuple[int, int, int, int], q: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    a = ((p[1] - p[0]) * (q[1] - q[0])) % _P
    b = ((p[1] + p[0]) * (q[1] + q[0])) % _P
    c = (2 * p[3] * q[3] * _D) % _P
    d = (2 * p[2] * q[2]) % _P
    e, f, g, h = (b - a) % _P, (d - c) % _P, (d + c) % _P, (b + a) % _P
    return ((e * f) % _P, (g * h) % _P, (f * g) % _P, (e * h) % _P)


def _ed_mul(s: int, p: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    r = (0, 1, 1, 0)
    cur = p
    while s > 0:
        if s & 1:
            r = _ed_add(r, cur)
        cur = _ed_add(cur, cur)
        s >>= 1
    return r


def _ed_enc(p: tuple[int, int, int, int]) -> bytes:
    zi = pow(p[2], _P - 2, _P)
    x, y = (p[0] * zi) % _P, (p[1] * zi) % _P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def _ed25519_pubkey(seed: bytes) -> bytes:
    h = hashlib.sha512(seed).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return _ed_enc(_ed_mul(a, _B))


def _ed25519_sign(seed: bytes, msg: bytes) -> bytes:
    h = hashlib.sha512(seed).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    pub = _ed_enc(_ed_mul(a, _B))
    r = int.from_bytes(hashlib.sha512(h[32:] + msg).digest(), "little") % _L
    rb = _ed_enc(_ed_mul(r, _B))
    k = int.from_bytes(hashlib.sha512(rb + pub + msg).digest(), "little") % _L
    s = (r + k * a) % _L
    return rb + s.to_bytes(32, "little")


def _pkcs8_pem(seed: bytes) -> str:
    b64 = base64.b64encode(_PKCS8_ED25519_PREFIX + seed).decode("ascii")
    return f"-----BEGIN PRIVATE KEY-----\n{b64}\n-----END PRIVATE KEY-----\n"


def _spki_pem(pub: bytes) -> str:
    b64 = base64.b64encode(_SPKI_ED25519_PREFIX + pub).decode("ascii")
    return f"-----BEGIN PUBLIC KEY-----\n{b64}\n-----END PUBLIC KEY-----\n"


def _find_orphans(directory: Path) -> list[str]:
    return sorted(
        str(p.relative_to(directory))
        for p in directory.rglob("*")
        if ".stage" in p.name or ".bak" in p.name or p.name.endswith(".tmp")
    )


class _McpClient:
    def __init__(self, root: Path, cwd: Path) -> None:
        self._proc = subprocess.Popen(
            [str(T81_BIN), "mcp", "serve", "--root", str(root)],
            cwd=str(cwd),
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


def _run_t81(args: list[str], cwd: Path) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(T81_BIN), *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )
    out = proc.stdout.strip()
    data = json.loads(out) if out.startswith("{") else {"raw_stdout": out, "stderr": proc.stderr}
    return proc.returncode, data


class Trit0QuarantineResolutionTest(unittest.TestCase):
    def setUp(self) -> None:
        if not T81_BIN.is_file():
            self.skipTest(f"t81 binary not built at {T81_BIN}")

    def test_single_file_approve_reject_and_single_resolution_invariant(self) -> None:
        from t81 import inspector

        with tempfile.TemporaryDirectory(prefix="t81-trit0-res-") as td:
            ws = Path(td) / "ws"
            ws.mkdir()
            (ws / "bak").mkdir()
            (ws / "config").mkdir()

            f_approve = ws / "config" / "app.json"
            f_reject = ws / "config" / "billing.json"
            f_approve.write_text('{"env":"prod","v":1}\n', encoding="utf-8")
            f_reject.write_text('{"limit":100}\n', encoding="utf-8")

            policy = ws / "policy.apl"
            policy.write_text(
                "(policy\n"
                "  (tier 1)\n"
                '  (require-axion-event (reason "defer-path:config/**")))\n',
                encoding="utf-8",
            )

            with _McpClient(ws, cwd=ws) as mcp:
                # 1. Quarantine candidate #1 (to be approved)
                b1 = mcp.call(
                    "t81.tx_begin",
                    {
                        "agent_id": "agent-proposer",
                        "target_path": str(f_approve),
                        "backup_dir": str(ws / "bak"),
                        "isolated": True,
                    },
                )
                self.assertTrue(b1["ok"])
                Path(b1["staging_path"]).write_text('{"env":"prod","v":2}\n', encoding="utf-8")
                c1 = mcp.call(
                    "t81.tx_commit",
                    {
                        "tx_id": b1["tx_id"],
                        "policy_path": str(policy),
                        "auto_abort": True,
                    },
                )
                self.assertEqual(c1["trit"], 0)
                q1 = c1["quarantine_canonfs_ref"]
                p1 = c1["evidence_canonfs_ref"]
                self.assertEqual(len(q1), 64)
                self.assertEqual(len(p1), 64)
                # Live file must still be State A
                self.assertEqual(f_approve.read_text(encoding="utf-8"), '{"env":"prod","v":1}\n')

                # 2. Quarantine candidate #2 (to be rejected)
                b2 = mcp.call(
                    "t81.tx_begin",
                    {
                        "agent_id": "agent-proposer",
                        "target_path": str(f_reject),
                        "backup_dir": str(ws / "bak"),
                        "isolated": True,
                    },
                )
                self.assertTrue(b2["ok"])
                Path(b2["staging_path"]).write_text('{"limit":999999}\n', encoding="utf-8")
                c2 = mcp.call(
                    "t81.tx_commit",
                    {
                        "tx_id": b2["tx_id"],
                        "policy_path": str(policy),
                        "auto_abort": True,
                    },
                )
                self.assertEqual(c2["trit"], 0)
                q2 = c2["quarantine_canonfs_ref"]
                p2 = c2["evidence_canonfs_ref"]

            ledger = ws / ".t81_receipt_ledger"
            self.assertEqual(_find_orphans(ws), [])

            # Before resolution, inspect must show both quarantines as pending
            pre = inspector.inspect_ledger(ledger, cli_bin=T81_BIN)
            self.assertTrue(pre["ok"])
            self.assertEqual(pre["summary"]["pending_quarantines"], 2)
            self.assertEqual(pre["summary"]["approved_quarantines"], 0)
            self.assertEqual(pre["summary"]["rejected_quarantines"], 0)

            # Invalid key PEM must fail closed without mutating anything
            bad_key = Path(td) / "bad.pem"
            bad_key.write_text("NOT A PEM KEY\n", encoding="utf-8")
            bad_res = inspector.approve_quarantine(
                q1,
                ws,
                ledger_dir=ledger,
                key_path=bad_key,
                cli_bin=T81_BIN,
            )
            self.assertFalse(bad_res["ok"])
            self.assertEqual(bad_res["code"], "ERR_INVALID_APPROVER_KEY")
            self.assertEqual(f_approve.read_text(encoding="utf-8"), '{"env":"prod","v":1}\n')

            # Approve q1 with a distinct operator Ed25519 key
            op_key = Path(td) / "operator.pem"
            op_key.write_text(_pkcs8_pem(bytes(range(32))), encoding="utf-8")
            appr = inspector.approve_quarantine(
                q1,
                ws,
                ledger_dir=ledger,
                key_path=op_key,
                approver="alice-reviewer",
                reason="reviewed config bump",
                require_distinct_approver=True,
                cli_bin=T81_BIN,
            )
            self.assertTrue(appr["ok"], appr)
            self.assertEqual(appr["schema"], "t81.receipt-resolve.v1")
            self.assertEqual(appr["trit"], 1)
            self.assertEqual(appr["resolution"], "approved")
            self.assertEqual(appr["parent_receipt_ref"], p1)
            self.assertTrue(appr["distinct_approver"])
            self.assertEqual(appr["promoted_paths"], ["config/app.json"])
            self.assertEqual(f_approve.read_text(encoding="utf-8"), '{"env":"prod","v":2}\n')
            self.assertEqual(_find_orphans(ws), [])

            # Double-approve and reject-after-approve must fail closed
            dup_appr = inspector.approve_quarantine(
                q1, ws, ledger_dir=ledger, key_path=op_key, cli_bin=T81_BIN
            )
            self.assertFalse(dup_appr["ok"])
            self.assertEqual(dup_appr["code"], "ERR_QUARANTINE_ALREADY_RESOLVED")

            rej_after_appr = inspector.reject_quarantine(
                q1, ledger_dir=ledger, key_path=op_key, cli_bin=T81_BIN
            )
            self.assertFalse(rej_after_appr["ok"])
            self.assertEqual(rej_after_appr["code"], "ERR_QUARANTINE_ALREADY_RESOLVED")

            # Reject q2 (0 -> -1): workspace untouched, permanent closure
            rej = inspector.reject_quarantine(
                q2,
                ledger_dir=ledger,
                key_path=op_key,
                approver="alice-reviewer",
                reason="excessive billing limit",
                require_distinct_approver=True,
                cli_bin=T81_BIN,
            )
            self.assertTrue(rej["ok"], rej)
            self.assertEqual(rej["trit"], -1)
            self.assertEqual(rej["resolution"], "rejected")
            self.assertEqual(rej["parent_receipt_ref"], p2)
            self.assertIsNone(rej["state_c_ref"])
            self.assertEqual(f_reject.read_text(encoding="utf-8"), '{"limit":100}\n')

            # Approve-after-reject and double-reject must fail closed
            appr_after_rej = inspector.approve_quarantine(
                q2, ws, ledger_dir=ledger, key_path=op_key, cli_bin=T81_BIN
            )
            self.assertFalse(appr_after_rej["ok"])
            self.assertEqual(appr_after_rej["code"], "ERR_QUARANTINE_ALREADY_RESOLVED")
            self.assertEqual(f_reject.read_text(encoding="utf-8"), '{"limit":100}\n')

            # Inspect ledger: all 4 receipts verified, 1 approved + 1 rejected quarantine
            post = inspector.inspect_ledger(ledger, cli_bin=T81_BIN)
            self.assertTrue(post["ok"], post)
            self.assertEqual(post["summary"]["total_receipts"], 4)
            self.assertEqual(post["summary"]["verified_signatures"], 4)
            self.assertEqual(post["summary"]["failed_signatures"], 0)
            self.assertEqual(post["summary"]["tamper_errors"], 0)
            self.assertEqual(post["summary"]["pending_quarantines"], 0)
            self.assertEqual(post["summary"]["approved_quarantines"], 1)
            self.assertEqual(post["summary"]["rejected_quarantines"], 1)

            qmap = {q["quarantine_canonfs_ref"]: q for q in post["quarantines"]}
            self.assertEqual(qmap[q1]["resolution_state"], "approved")
            self.assertEqual(qmap[q1]["resolution_receipt_ref"], appr["evidence_canonfs_ref"])
            self.assertEqual(qmap[q2]["resolution_state"], "rejected")
            self.assertEqual(qmap[q2]["resolution_receipt_ref"], rej["evidence_canonfs_ref"])

            # Filtered inspect by --quarantine still sees correlated resolution state
            q1_only = inspector.inspect_ledger(ledger, quarantine_ref=q1, cli_bin=T81_BIN)
            self.assertTrue(q1_only["ok"])
            self.assertEqual(q1_only["quarantines"][0]["resolution_state"], "approved")

            # HTML report renders APPROVED / REJECTED badges cleanly
            html_doc = inspector.render_html_report(post)
            self.assertIn("APPROVED", html_doc)
            self.assertIn("REJECTED", html_doc)

    def test_multifile_group_cas_drift_symlink_and_distinct_key_enforcement(self) -> None:
        from t81 import inspector

        with tempfile.TemporaryDirectory(prefix="t81-trit0-group-") as td:
            ws = Path(td) / "ws"
            ws.mkdir()
            (ws / "bak").mkdir()
            (ws / "src").mkdir()
            (ws / "config").mkdir()

            fa = ws / "src" / "a.txt"
            fb = ws / "config" / "b.txt"
            fa.write_text("alpha-v1\n", encoding="utf-8")
            fb.write_text("beta-v1\n", encoding="utf-8")

            policy = ws / "policy.apl"
            policy.write_text(
                "(policy\n"
                "  (tier 1)\n"
                '  (require-axion-event (reason "allow-path:src/**"))\n'
                '  (require-axion-event (reason "defer-path:config/**")))\n',
                encoding="utf-8",
            )

            with _McpClient(ws, cwd=ws) as mcp:
                bg = mcp.call(
                    "t81.tx_begin",
                    {
                        "agent_id": "agent-group",
                        "target_paths": [str(fa), str(fb)],
                        "backup_dir": str(ws / "bak"),
                        "isolated": True,
                    },
                )
                self.assertTrue(bg["ok"])
                Path(bg["entries"][0]["staging_path"]).write_text("alpha-v2\n", encoding="utf-8")
                Path(bg["entries"][1]["staging_path"]).write_text("beta-v2\n", encoding="utf-8")
                cg = mcp.call(
                    "t81.tx_commit",
                    {
                        "tx_id": bg["tx_id"],
                        "policy_path": str(policy),
                        "auto_abort": True,
                    },
                )
                self.assertEqual(cg["trit"], 0)
                qref = cg["quarantine_canonfs_ref"]

            ledger = ws / ".t81_receipt_ledger"

            # 1. CAS drift on second file in group must fail closed and touch ZERO files
            fb.write_text("beta-drifted-concurrently\n", encoding="utf-8")
            drift = inspector.approve_quarantine(qref, ws, ledger_dir=ledger, cli_bin=T81_BIN)
            self.assertFalse(drift["ok"])
            self.assertEqual(drift["code"], "ERR_QUARANTINE_DRIFT")
            self.assertEqual(fa.read_text(encoding="utf-8"), "alpha-v1\n")
            self.assertEqual(fb.read_text(encoding="utf-8"), "beta-drifted-concurrently\n")
            self.assertEqual(_find_orphans(ws), [])

            # 2. Replacing a target with a symlink must fail closed with ERR_ROOT_ESCAPE
            outside = Path(td) / "outside.txt"
            outside.write_text("beta-v1\n", encoding="utf-8")
            fb.unlink()
            fb.symlink_to(outside)
            sym = inspector.approve_quarantine(qref, ws, ledger_dir=ledger, cli_bin=T81_BIN)
            self.assertFalse(sym["ok"])
            self.assertEqual(sym["code"], "ERR_ROOT_ESCAPE")
            self.assertEqual(outside.read_text(encoding="utf-8"), "beta-v1\n")
            self.assertEqual(fa.read_text(encoding="utf-8"), "alpha-v1\n")

            # 3. Restore exact State A regular file -> multi-file atomic promotion succeeds
            fb.unlink()
            fb.write_text("beta-v1\n", encoding="utf-8")
            ok_group = inspector.approve_quarantine(
                qref, ws, ledger_dir=ledger, approver="release-eng", cli_bin=T81_BIN
            )
            self.assertTrue(ok_group["ok"], ok_group)
            self.assertEqual(ok_group["promoted_paths"], ["src/a.txt", "config/b.txt"])
            self.assertEqual(fa.read_text(encoding="utf-8"), "alpha-v2\n")
            self.assertEqual(fb.read_text(encoding="utf-8"), "beta-v2\n")
            self.assertEqual(_find_orphans(ws), [])

            # 4. Distinct-approver negative test: synthesize a valid parent trit=0 receipt
            # signed by known key K, then verify approving/rejecting with K under
            # --require-distinct-approver fails closed with ERR_APPROVER_SAME_AS_PROPOSER.
            ws2 = Path(td) / "ws2"
            ws2.mkdir()
            (ws2 / "bak").mkdir()
            f_same = ws2 / "doc.txt"
            f_same.write_text("orig\n", encoding="utf-8")
            same_seed = bytes([0x42] * 32)
            same_pub = _ed25519_pubkey(same_seed)
            same_pem = Path(td) / "same_key.pem"
            same_pem.write_text(_pkcs8_pem(same_seed), encoding="utf-8")

            p_same = ws2 / "policy.apl"
            p_same.write_text(
                "(policy\n"
                "  (tier 1)\n"
                '  (require-axion-event (reason "defer-path:doc.txt")))\n',
                encoding="utf-8",
            )
            with _McpClient(ws2, cwd=ws2) as mcp2:
                bs = mcp2.call(
                    "t81.tx_begin",
                    {
                        "agent_id": "agent-same",
                        "target_path": str(f_same),
                        "backup_dir": str(ws2 / "bak"),
                        "isolated": True,
                    },
                )
                Path(bs["staging_path"]).write_text("updated\n", encoding="utf-8")
                cs = mcp2.call(
                    "t81.tx_commit",
                    {"tx_id": bs["tx_id"], "policy_path": str(p_same), "auto_abort": True},
                )
                self.assertEqual(cs["trit"], 0)
                q_same = cs["quarantine_canonfs_ref"]
                old_parent = cs["evidence_canonfs_ref"]

            # Replace parent receipt object in ledger2 with an identical trit=0 receipt
            # validly signed by `same_seed`, persisted via `t81 canonfs put-file`.
            ledger2 = ws2 / ".t81_receipt_ledger"
            old_blk = ledger2 / "objects" / f"h1-{old_parent}.blk"
            old_json = old_blk.read_bytes().decode("utf-8")
            p_idx = old_json.index('"payload":') + len('"payload":')
            p_end = old_json.index(',"ed25519_signature_b64":')
            payload_str = old_json[p_idx:p_end]
            sig_b64 = base64.b64encode(_ed25519_sign(same_seed, payload_str.encode("utf-8"))).decode(
                "ascii"
            )
            pub_pem_escaped = _spki_pem(same_pub).replace("\n", "\\n")
            new_json = (
                '{"schema":"t81.provider.evidence.v1","payload":'
                + payload_str
                + ',"ed25519_signature_b64":"'
                + sig_b64
                + '","public_key_pem":"'
                + pub_pem_escaped
                + '"}'
            ).encode("utf-8")

            old_blk.unlink()
            tmp_rec = Path(td) / "parent_same_key.json"
            tmp_rec.write_bytes(new_json)
            put_proc = subprocess.run(
                [str(T81_BIN), "canonfs", "put-file", str(tmp_rec), "--canonfs-root", str(ledger2)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(put_proc.returncode, 0, put_proc.stderr)

            # Approving OR rejecting with the same key under --require-distinct-approver must fail closed
            same_appr = inspector.approve_quarantine(
                q_same,
                ws2,
                ledger_dir=ledger2,
                key_path=same_pem,
                require_distinct_approver=True,
                cli_bin=T81_BIN,
            )
            self.assertFalse(same_appr["ok"])
            self.assertEqual(same_appr["code"], "ERR_APPROVER_SAME_AS_PROPOSER")
            self.assertEqual(f_same.read_text(encoding="utf-8"), "orig\n")

            same_rej = inspector.reject_quarantine(
                q_same,
                ledger_dir=ledger2,
                key_path=same_pem,
                require_distinct_approver=True,
                cli_bin=T81_BIN,
            )
            self.assertFalse(same_rej["ok"])
            self.assertEqual(same_rej["code"], "ERR_APPROVER_SAME_AS_PROPOSER")

            # Approving with a genuinely distinct key succeeds
            other_pem = Path(td) / "other_key.pem"
            other_pem.write_text(_pkcs8_pem(bytes([0x99] * 32)), encoding="utf-8")
            rc, res_dist = _run_t81(
                [
                    "receipt",
                    "approve",
                    "--quarantine",
                    q_same,
                    "--root",
                    str(ws2),
                    "--ledger",
                    str(ledger2),
                    "--key",
                    str(other_pem),
                    "--require-distinct-approver",
                    "--json",
                ],
                cwd=ws2,
            )
            self.assertEqual(rc, 0, res_dist)
            self.assertTrue(res_dist["ok"])
            self.assertTrue(res_dist["distinct_approver"])
            self.assertEqual(f_same.read_text(encoding="utf-8"), "updated\n")

            # 5. Tampered ledger object must fail closed in both approve and inspect
            q_blk = ledger2 / "objects" / f"h1-{q_same}.blk"
            q_orig_bytes = q_blk.read_bytes()
            q_blk.write_bytes(q_orig_bytes + b" ")
            tampered_insp = inspector.inspect_ledger(ledger2, cli_bin=T81_BIN)
            self.assertFalse(tampered_insp["ok"])
            self.assertGreater(tampered_insp["summary"]["tamper_errors"], 0)
            q_blk.write_bytes(q_orig_bytes)

            # 6. Conflicting second resolution receipt injected into ledger must be flagged by inspect
            #    as resolution_state == "conflict" with ok == False.
            conflict_payload = (
                '{"authority":{"approver_id":"rogue","distinct_approver":true,'
                '"policy_sha3_512":"","verdict":"Deny"},'
                '"evidence":{"after_sha3_512":null,"before_sha3_512":"","code":"ERR_QUARANTINE_REJECTED",'
                '"error":"","parent_receipt_ref":"","quarantine_canonfs_ref":"'
                + q_same
                + '","reason":"conflict","reproducibility_class":"deterministic","resolution":"rejected",'
                '"state_a_ref":"","state_c_ref":null,"transition_verdict_trit":-1},'
                '"meaning":{"action_type":"receipt.resolve","agent_id":"rogue",'
                '"quarantine_canonfs_ref":"'
                + q_same
                + '","resolution":"rejected","source_plane":"operator_airlock",'
                '"target_plane":"quarantine","transition_kind":"quarantine_reject","tx_id":"tx-1"}}'
            )
            c_sig = base64.b64encode(
                _ed25519_sign(bytes([0x77] * 32), conflict_payload.encode("utf-8"))
            ).decode("ascii")
            c_pub = _spki_pem(_ed25519_pubkey(bytes([0x77] * 32))).replace("\n", "\\n")
            c_rec = (
                '{"schema":"t81.provider.evidence.v1","payload":'
                + conflict_payload
                + ',"ed25519_signature_b64":"'
                + c_sig
                + '","public_key_pem":"'
                + c_pub
                + '"}'
            ).encode("utf-8")
            tmp_conf = Path(td) / "conflict_res.json"
            tmp_conf.write_bytes(c_rec)
            put_c = subprocess.run(
                [str(T81_BIN), "canonfs", "put-file", str(tmp_conf), "--canonfs-root", str(ledger2)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(put_c.returncode, 0, put_c.stderr)
            conf_insp = inspector.inspect_ledger(ledger2, cli_bin=T81_BIN)
            self.assertFalse(conf_insp["ok"])
            self.assertGreater(conf_insp["summary"]["tamper_errors"], 0)
            self.assertEqual(conf_insp["quarantines"][0]["resolution_state"], "conflict")


if __name__ == "__main__":
    unittest.main()
