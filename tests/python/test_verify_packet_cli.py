"""End-to-end tests for native C++ `t81 receipt verify-packet` CLI."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
T81_BIN = Path(os.environ.get("T81_BIN", str(REPO_ROOT / "build" / "t81")))


def _sha3_512_prefixed(data: bytes) -> str:
    return "sha3-512:" + hashlib.sha3_512(data).hexdigest()


class TestVerifyPacketCli(unittest.TestCase):
    def setUp(self) -> None:
        if not T81_BIN.exists():
            self.skipTest(f"t81 binary not built at {T81_BIN}")

    def _make_packet(self, td: Path) -> Path:
        pkt = td / "pkt"
        pkt.mkdir()
        rep_bytes = b'{"ok":true}\n'
        trace_bytes = b'{"task_id":"t01"}\n'
        (pkt / "eval_report.json").write_bytes(rep_bytes)
        (pkt / "raw_traces.jsonl").write_bytes(trace_bytes)
        manifest = {
            "schema": "t81.eval-packet-manifest.v1",
            "evidence_class": "local_process_measured",
            "promotion_gate_status": "d2_candidate_requires_human_review",
            "artifacts": {
                "eval_report.json": _sha3_512_prefixed(rep_bytes),
                "raw_traces.jsonl": _sha3_512_prefixed(trace_bytes),
            },
        }
        canon = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
        manifest["manifest_sha3_512"] = _sha3_512_prefixed(canon)
        (pkt / "packet_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return pkt

    def test_valid_crlf_tamper_and_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pkt = self._make_packet(Path(td))

            # 1. Valid packet -> exit 0, trit=+1
            ok = subprocess.run(
                [str(T81_BIN), "receipt", "verify-packet", "--packet", str(pkt), "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(ok.returncode, 0, (ok.stdout, ok.stderr))
            out = json.loads(ok.stdout)
            self.assertEqual(out["schema"], "t81.eval-packet-verify.v1")
            self.assertTrue(out["ok"] and out["trit"] == 1)
            self.assertEqual(out["evidence_class"], "local_process_measured")

            # 2. Windows CRLF line endings normalize identically -> still exit 0
            (pkt / "eval_report.json").write_bytes(b'{"ok":true}\r\n')
            ok_crlf = subprocess.run(
                [str(T81_BIN), "receipt", "verify-packet", "--packet", str(pkt), "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(ok_crlf.returncode, 0, ok_crlf.stdout)

            # 3. Tampered artifact -> exit 1, ERR_ARTIFACT_DIGEST_MISMATCH
            (pkt / "raw_traces.jsonl").write_bytes(b'{"task_id":"tampered"}\n')
            bad = subprocess.run(
                [str(T81_BIN), "receipt", "verify-packet", "--packet", str(pkt), "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(bad.returncode, 1, bad.stdout)
            self.assertEqual(json.loads(bad.stdout)["code"], "ERR_ARTIFACT_DIGEST_MISMATCH")

            # 4. Path traversal artifact key -> exit 1, ERR_UNSAFE_ARTIFACT_PATH
            manifest = json.loads((pkt / "packet_manifest.json").read_text(encoding="utf-8"))
            manifest["artifacts"]["../escape.json"] = "sha3-512:" + ("0" * 128)
            (pkt / "packet_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            trav = subprocess.run(
                [str(T81_BIN), "receipt", "verify-packet", "--packet", str(pkt), "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(trav.returncode, 1, trav.stdout)
            self.assertEqual(json.loads(trav.stdout)["code"], "ERR_UNSAFE_ARTIFACT_PATH")


if __name__ == "__main__":
    unittest.main()
