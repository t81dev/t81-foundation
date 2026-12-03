#!/usr/bin/env python3
"""Pre-Commit Gate Demo: scripted MCP driver for `t81 mcp serve`.

Drives `t81 mcp serve --root <workspace>` over JSON-RPC 2.0 (stdin/stdout) with an
immutable (0444) `axion_root.apl` and walks three acts:

  Act 1a  isolated tx, staged bytes whose SHA3-512 is NOT on the allowlist
          -> ERR_POLICY_HASH_DENIED, auto-abort, live target never touched.
  Act 1b  isolated tx, allowlisted bytes + TISC subgraph that fails static
          verification (TMatMul without AxVerify) -> ERR_VM_VERIFY_FAILED,
          auto-abort, live target never touched.
  Act 2   isolated tx, allowlisted bytes + valid TISC subgraph -> both gates
          pass, T81VM runs twice with identical receipts, staged bytes are
          published, an Ed25519 receipt is sealed, and `t81 receipt export`
          writes an offline forensic bundle.
  Act 3   offline verification of that bundle (manifest, Ed25519, optional
          artifact and gate-evidence bindings) followed by a 1-byte tamper
          that must be rejected.

Scope: this exercises existing primitives only. The `bytecode_hex` is supplied by
the client, is not pinned by the policy, and is not tied to the staged file's
content; see README.md ("Claims allowed and not allowed").
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
AGENT_ID = "demo-agent"
TARGET_NAME = "release_manifest.json"

LIVE_BYTES = b'{"release":"1.0","channel":"stable"}\n'
CANDIDATE_BYTES = b'{"release":"1.1","channel":"stable"}\n'
ROGUE_BYTES = b'{"release":"1.1","channel":"stable","debug_backdoor":true}\n'


def sha3_512(data: bytes) -> str:
    return "sha3-512:" + hashlib.sha3_512(data).hexdigest()


def short(digest: str) -> str:
    return digest.split(":", 1)[-1][:16] + "..."


def _enc_insn(op: int, a: int = 0, b: int = 0, c: int = 0) -> bytes:
    return struct.pack("<Biii", op, a, b, c)


def build_valid_subgraph() -> str:
    """Pure-compute TISC v1.9.0 subgraph (balanced-ternary dot product, oracle = 15).

    Same program as tests/qemu/test_boot_to_receipt_contract.py::_build_dot_subgraph.
    Opcodes: Halt=1, LoadImm=2, Add=5, Sub=6.
    """
    return (
        _enc_insn(2, 0, 13, 0)
        + _enc_insn(2, 1, 9, 0)
        + _enc_insn(5, 2, 0, 1)
        + _enc_insn(2, 3, 5, 0)
        + _enc_insn(2, 4, 2, 0)
        + _enc_insn(5, 5, 3, 4)
        + _enc_insn(6, 6, 2, 5)
        + _enc_insn(1, 0, 0, 0)
    ).hex()


def build_invalid_subgraph() -> str:
    """WeightsLoad -> ChkShape -> TMatMul -> Halt with the AxVerify step omitted.

    Opcodes: Halt=1, AxVerify=24, TMatMul=34, ChkShape=45, WeightsLoad=72.
    Static verification rejects it with REJECT_UNVERIFIED_POLICY.
    """
    return (
        _enc_insn(72, 1, 0, 0)
        + _enc_insn(45, 1, 4096, 4096)
        + _enc_insn(34, 10, 0, 1)
        + _enc_insn(1, 0, 0, 0)
    ).hex()


def find_t81_bin() -> Path:
    env_bin = os.environ.get("T81_BIN")
    if env_bin and Path(env_bin).is_file():
        return Path(env_bin)
    try:
        import t81  # type: ignore

        if hasattr(t81, "cli_path"):
            return Path(t81.cli_path())
    except Exception:
        pass
    for cand in (ROOT / "build" / "t81", ROOT / "build" / "t81.exe"):
        if cand.is_file():
            return cand
    found = shutil.which("t81")
    if found:
        return Path(found)
    raise FileNotFoundError("t81 CLI not found (cmake --build build --target t81, or set T81_BIN)")


class McpSession:
    """Minimal JSON-RPC 2.0 client over `t81 mcp serve --root <ws>`."""

    def __init__(self, t81_bin: Path, root: Path) -> None:
        self._proc = subprocess.Popen(
            [str(t81_bin), "mcp", "serve", "--root", str(root)],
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
        line = self._proc.stdout.readline()
        if not line:
            raise RuntimeError(f"MCP server closed stdout during {name}")
        return json.loads(line)["result"]["structured"]

    def close(self) -> None:
        for stream in (self._proc.stdin, self._proc.stdout, self._proc.stderr):
            if stream:
                stream.close()
        self._proc.wait(timeout=5)

    def __enter__(self) -> "McpSession":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()


def _orphans(directory: Path) -> list[str]:
    found = []
    for p in directory.rglob("*"):
        if ".stage" in p.name or ".bak" in p.name or p.name.endswith(".tmp"):
            found.append(str(p.relative_to(directory)))
    return sorted(found)


# --------------------------------------------------------------------------- #
# Offline verification (Act 3)
# --------------------------------------------------------------------------- #


def _loads_strict_json(text: str) -> Any:
    def _reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for k, v in pairs:
            if k in obj:
                raise ValueError(f"Duplicate JSON key rejected: {k}")
            obj[k] = v
        return obj

    return json.loads(text, object_pairs_hook=_reject_duplicates)


def _extract_canonical_payload(raw_text: str) -> str:
    pat = '"payload":'
    start = raw_text.find(pat)
    end = raw_text.find(',"ed25519_signature_b64":')
    if start == -1 or end == -1 or end <= start + len(pat):
        raise ValueError("receipt_raw.json missing canonical payload slice")
    return raw_text[start + len(pat) : end]


def _verify_ed25519(bundle_id: str, payload_json: str, sig_b64: str, pub_pem: str) -> tuple[bool, str]:
    """Verify with `t81.verify_dag` when the SDK is installed, else OpenSSL 3 Ed25519."""
    try:
        import t81  # type: ignore

        res = t81.verify_dag(
            [
                {
                    "bundle_id": bundle_id,
                    "parent_bundle_ids": [],
                    "canonical_signing_payload": payload_json,
                    "signature_b64": sig_b64,
                    "public_key_pem": pub_pem,
                }
            ]
        )
        ok = bool(res.get("ok")) and res.get("verified_nodes") == 1
        return ok, "t81.verify_dag" if ok else str(res.get("code") or "ERR_RECEIPT_VERIFY_FAILED")
    except ImportError:
        pass

    openssl = shutil.which("openssl")
    if openssl is None:
        return False, "ERR_NO_ED25519_VERIFIER"
    with tempfile.TemporaryDirectory(prefix="t81-gate-demo-verify-") as td:
        p = Path(td)
        (p / "pub.pem").write_text(pub_pem, encoding="utf-8")
        (p / "msg.bin").write_bytes(payload_json.encode("utf-8"))
        try:
            (p / "sig.bin").write_bytes(base64.b64decode(sig_b64, validate=True))
        except Exception:
            return False, "ERR_RECEIPT_VERIFY_FAILED"
        proc = subprocess.run(
            [
                openssl, "pkeyutl", "-verify", "-pubin", "-inkey", str(p / "pub.pem"),
                "-rawin", "-in", str(p / "msg.bin"), "-sigfile", str(p / "sig.bin"),
            ],
            capture_output=True,
        )
        return proc.returncode == 0, "openssl-ed25519" if proc.returncode == 0 else "ERR_RECEIPT_VERIFY_FAILED"


def verify_bundle_offline(
    bundle_dir: Path,
    *,
    artifact: Path | None = None,
    gate_evidence: Path | None = None,
    expected_policy_sha3_512: str | None = None,
) -> dict[str, Any]:
    """Verify a `t81 receipt export` directory with no server and no network.

    Always checks: manifest.sha3-512, bundle->receipt digest link, Ed25519 over the
    canonical signing payload. Optionally checks (each only if its input is given):
      - artifact bytes SHA3-512 == signed `state_c_ref`
      - gate evidence: sha3-512(before|after|agent_id|vm_execution_receipt)
        == signed `commit_receipt` (shows the TISC execution receipt is bound into
        the signed commit; it does NOT re-run the bytecode)
      - signed policy digest == expected_policy_sha3_512
    Returns every check result; `code` is the first failure, else VERIFIED.
    """
    checks: dict[str, bool | None] = {
        "manifest": False,
        "bundle_links_receipt": False,
        "ed25519": False,
        "artifact": None,
        "gate_binding": None,
        "policy_pin": None,
    }
    failures: list[str] = []
    result: dict[str, Any] = {"ok": False, "code": "ERR_BUNDLE_UNREADABLE", "checks": checks}
    try:
        bundle_bytes = (bundle_dir / "bundle.json").read_bytes()
        raw_bytes = (bundle_dir / "receipt_raw.json").read_bytes()
        manifest_text = (bundle_dir / "manifest.sha3-512").read_text(encoding="utf-8")
        raw_text = raw_bytes.decode("utf-8")
        bundle_obj = _loads_strict_json(bundle_bytes.decode("utf-8"))
        raw_obj = _loads_strict_json(raw_text)
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        result["all_failures"] = ["ERR_BUNDLE_UNREADABLE"]
        result["error"] = str(exc)
        return result

    manifest = {
        parts[1]: parts[0]
        for parts in (ln.split() for ln in manifest_text.splitlines() if ln.strip())
        if len(parts) == 2
    }
    checks["manifest"] = (
        manifest.get("bundle.json") == sha3_512(bundle_bytes)
        and manifest.get("receipt_raw.json") == sha3_512(raw_bytes)
    )
    if not checks["manifest"]:
        failures.append("ERR_MANIFEST_DIGEST_MISMATCH")
    checks["bundle_links_receipt"] = bundle_obj.get("raw_sha3_512") == sha3_512(raw_bytes)
    if not checks["bundle_links_receipt"]:
        failures.append("ERR_BUNDLE_RECEIPT_LINK_MISMATCH")

    sig_b64 = raw_obj.get("ed25519_signature_b64", "")
    pub_pem = raw_obj.get("public_key_pem", "")
    verifier = ""
    if not sig_b64 or not pub_pem:
        failures.append("ERR_MISSING_SIGNATURE")
    else:
        try:
            payload_json = _extract_canonical_payload(raw_text)
            checks["ed25519"], verifier = _verify_ed25519(
                str(bundle_obj.get("receipt_canonfs_ref", "")), payload_json, sig_b64, pub_pem
            )
        except ValueError:
            checks["ed25519"] = False
        if not checks["ed25519"]:
            failures.append("ERR_RECEIPT_VERIFY_FAILED")

    payload = raw_obj.get("payload", {}) if isinstance(raw_obj, dict) else {}
    evidence = payload.get("evidence", {})
    if artifact is not None:
        checks["artifact"] = (
            artifact.is_file() and sha3_512(artifact.read_bytes()) == evidence.get("state_c_ref")
        )
        if not checks["artifact"]:
            failures.append("ERR_ARTIFACT_DIGEST_MISMATCH")
    if gate_evidence is not None:
        try:
            ge = _loads_strict_json(gate_evidence.read_text(encoding="utf-8"))
            recomputed = sha3_512(
                f'{evidence.get("before_sha3_512")}|{evidence.get("after_sha3_512")}|'
                f'{payload.get("meaning", {}).get("agent_id")}|{ge["vm_execution_receipt"]}'.encode()
            )
            checks["gate_binding"] = recomputed == evidence.get("commit_receipt")
        except (OSError, ValueError, KeyError):
            checks["gate_binding"] = False
        if not checks["gate_binding"]:
            failures.append("ERR_GATE_BINDING_MISMATCH")
    if expected_policy_sha3_512 is not None:
        checks["policy_pin"] = payload.get("authority", {}).get("policy_sha3_512") == expected_policy_sha3_512
        if not checks["policy_pin"]:
            failures.append("ERR_POLICY_DIGEST_MISMATCH")

    result.update(
        {
            "ok": not failures,
            "code": failures[0] if failures else "VERIFIED",
            "all_failures": failures,
            "ed25519_verifier": verifier,
            "receipt_canonfs_ref": bundle_obj.get("receipt_canonfs_ref", ""),
            "after_sha3_512": evidence.get("after_sha3_512"),
        }
    )
    return result


def flip_one_byte(src_dir: Path, dst_dir: Path, filename: str = "receipt_raw.json") -> int:
    """Copy `src_dir` to `dst_dir` and flip one byte of `filename`; return the offset."""
    shutil.copytree(src_dir, dst_dir)
    target = dst_dir / filename
    data = bytearray(target.read_bytes())
    offset = data.find(b'"after_sha3_512":"sha3-512:') + len(b'"after_sha3_512":"sha3-512:') + 4
    if offset < 4 or offset >= len(data):
        offset = len(data) // 2
    data[offset] ^= 0x01
    target.write_bytes(bytes(data))
    return offset


# --------------------------------------------------------------------------- #
# Demo run
# --------------------------------------------------------------------------- #


def run_demo(t81_bin: Path, out_dir: Path, *, say: Any = print) -> dict[str, Any]:
    """Run all acts. Writes the offline handoff set under `out_dir` and returns evidence."""
    out_dir.mkdir(parents=True, exist_ok=True)
    good_bc = build_valid_subgraph()
    bad_bc = build_invalid_subgraph()
    evidence: dict[str, Any] = {"schema": "t81.pre-commit-gate-demo.v1", "acts": {}}

    ws = Path(tempfile.mkdtemp(prefix="t81-gate-demo-ws-"))
    pol = ws / "axion_root.apl"
    try:
        bak = ws / "tx_bak"
        bak.mkdir()
        live = ws / TARGET_NAME
        live.write_bytes(LIVE_BYTES)
        pol.write_text(
            "(policy\n  (tier 1)\n"
            f'  (allowed-tensor-hashes ["{sha3_512(CANDIDATE_BYTES)}"]))\n',
            encoding="utf-8",
        )
        os.chmod(pol, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
        live_before = sha3_512(live.read_bytes())

        say("== Setup ==")
        say(f"  live target        {TARGET_NAME}  sha3-512 {short(live_before)}")
        say(f"  axion_root.apl     mode {oct(pol.stat().st_mode & 0o777)} (immutable policy root)")
        say(f"  allowlisted digest {short(sha3_512(CANDIDATE_BYTES))}  (approved candidate)")

        with McpSession(t81_bin, ws) as mcp:
            v_good = mcp.call("t81.verify_subgraph", {"bytecode_hex": good_bc})
            v_bad = mcp.call("t81.verify_subgraph", {"bytecode_hex": bad_bc})
            say(f"  TISC gate program  valid   {v_good['verdict']}  prog {short(v_good['program_sha3_512'])}")
            say(f"  TISC gate program  invalid {v_bad['verdict']}  prog {short(v_bad['program_sha3_512'])}")
            say("  note: bytecode is client-supplied and not pinned by policy (see README)")
            evidence["tisc"] = {
                "valid_program_sha3_512": v_good["program_sha3_512"],
                "valid_verdict": v_good["verdict"],
                "invalid_program_sha3_512": v_bad["program_sha3_512"],
                "invalid_verdict": v_bad["verdict"],
            }

            def attempt(data: bytes, bytecode_hex: str | None, *, auto_abort: bool) -> tuple[dict, dict]:
                b = mcp.call(
                    "t81.tx_begin",
                    {
                        "target_path": str(live),
                        "backup_dir": str(bak),
                        "agent_id": AGENT_ID,
                        "isolated": True,
                    },
                )
                Path(b["staging_path"]).write_bytes(data)
                args: dict[str, Any] = {
                    "tx_id": b["tx_id"],
                    "policy_path": str(pol),
                    "agent_id": AGENT_ID,
                }
                if auto_abort:
                    args["auto_abort_on_deny"] = True
                if bytecode_hex is not None:
                    args["bytecode_hex"] = bytecode_hex
                return b, mcp.call("t81.tx_commit", args)

            def record_deny(key: str, title: str, c: dict) -> None:
                live_after = sha3_512(live.read_bytes())
                rec = {
                    "ok": c.get("ok"),
                    "trit": c.get("trit"),
                    "code": c.get("code"),
                    "error": c.get("error"),
                    "committed": c.get("committed"),
                    "auto_aborted": c.get("auto_aborted"),
                    "signed": "ed25519_signature_b64" in c,
                    "live_sha3_512_before": live_before,
                    "live_sha3_512_after": live_after,
                    "live_unchanged": live_after == live_before,
                    "orphans": _orphans(ws),
                }
                evidence["acts"][key] = rec
                say(f"== {title} ==")
                say(f"  tx_commit -> trit={rec['trit']} code={rec['code']} auto_aborted={rec['auto_aborted']}")
                say(f"  reason: {rec['error']}")
                say(f"  unsigned deny JSON: {not rec['signed']}")
                say(f"  live target sha3-512 {short(live_after)}  unchanged={rec['live_unchanged']}  orphans={rec['orphans']}")

            _, c1a = attempt(ROGUE_BYTES, good_bc, auto_abort=True)
            record_deny("1a_hash_not_allowlisted", "Act 1a: unapproved artifact digest", c1a)
            _, c1b = attempt(CANDIDATE_BYTES, bad_bc, auto_abort=True)
            record_deny("1b_tisc_gate_rejects", "Act 1b: allowlisted bytes, TISC subgraph fails", c1b)

            _, c2 = attempt(CANDIDATE_BYTES, good_bc, auto_abort=True)
            live_after = sha3_512(live.read_bytes())
            evidence["acts"]["2_commit"] = {
                "ok": c2.get("ok"),
                "trit": c2.get("trit"),
                "committed": c2.get("committed"),
                "agent_id": c2.get("agent_id"),
                "before_sha3_512": c2.get("before_sha3_512"),
                "after_sha3_512": c2.get("after_sha3_512"),
                "commit_receipt": c2.get("commit_receipt"),
                "policy_sha3_512": c2.get("policy_sha3_512"),
                "vm_execution_receipt": c2.get("vm_execution_receipt"),
                "repeat_sha3_identical": c2.get("repeat_sha3_identical"),
                "dualrail_fallback_count": c2.get("dualrail_fallback_count"),
                "signed": bool(c2.get("ed25519_signature_b64")),
                "live_sha3_512_after": live_after,
                "live_matches_candidate": live.read_bytes() == CANDIDATE_BYTES,
                "orphans": _orphans(ws),
            }
            say("== Act 2: both gates pass, atomic publish, sealed receipt ==")
            say(f"  tx_commit -> trit={c2.get('trit')} committed={c2.get('committed')} repeat_sha3_identical={c2.get('repeat_sha3_identical')}")
            say(f"  live target sha3-512 {short(live_before)} -> {short(live_after)}")
            say(f"  vm_execution_receipt {short(str(c2.get('vm_execution_receipt')))}  commit_receipt {short(str(c2.get('commit_receipt')))}")
            if not (c2.get("ok") is True and c2.get("trit") == 1):
                raise RuntimeError(f"Act 2 commit failed unexpectedly: {c2}")

        bundle_dir = out_dir / "forensic_bundle"
        if bundle_dir.exists():
            shutil.rmtree(bundle_dir)
        exp = subprocess.run(
            [
                str(t81_bin), "receipt", "export",
                "--receipt", c2["evidence_canonfs_ref"],
                "--ledger", str(ws / ".t81_receipt_ledger"),
                "--out", str(bundle_dir), "--json",
            ],
            capture_output=True, text=True,
        )
        if exp.returncode != 0:
            raise RuntimeError(f"t81 receipt export failed: {exp.stderr or exp.stdout}")
        artifact_copy = out_dir / "artifact" / TARGET_NAME
        artifact_copy.parent.mkdir(exist_ok=True)
        shutil.copy2(live, artifact_copy)
        gate_path = out_dir / "gate_evidence.json"
        gate_path.write_text(
            json.dumps(
                {
                    "schema": "t81.pre-commit-gate-demo.gate-evidence.v1",
                    "note": "Unsigned sidecar. Integrity comes only from recomputing the signed commit_receipt.",
                    "agent_id": AGENT_ID,
                    "program_sha3_512": v_good["program_sha3_512"],
                    "bytecode_hex": good_bc,
                    "vm_execution_receipt": c2["vm_execution_receipt"],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        say(f"  t81 receipt export -> {bundle_dir}")

        say("== Act 3: offline verification (no server, no network) ==")
        policy_pin = c2["policy_sha3_512"]
        ok_res = verify_bundle_offline(
            bundle_dir, artifact=artifact_copy, gate_evidence=gate_path,
            expected_policy_sha3_512=policy_pin,
        )
        say(f"  verify bundle            -> {'PASS' if ok_res['ok'] else 'FAIL'} ({ok_res['code']}; ed25519 via {ok_res['ed25519_verifier']})")
        tamper_dir = out_dir / "forensic_bundle_tampered"
        if tamper_dir.exists():
            shutil.rmtree(tamper_dir)
        offset = flip_one_byte(bundle_dir, tamper_dir)
        bad_res = verify_bundle_offline(
            tamper_dir, artifact=artifact_copy, gate_evidence=gate_path,
            expected_policy_sha3_512=policy_pin,
        )
        say(f"  flip 1 byte (receipt_raw.json @ {offset}) -> {'PASS' if bad_res['ok'] else 'FAIL'} ({bad_res['code']}; all={bad_res['all_failures']})")
        evidence["acts"]["3_verify"] = {
            "genuine": ok_res,
            "tampered": bad_res,
            "tampered_offset": offset,
            "policy_pin": policy_pin,
        }
        evidence["handoff_dir"] = str(out_dir)
        (out_dir / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        return evidence
    finally:
        if pol.exists():
            os.chmod(pol, stat.S_IRUSR | stat.S_IWUSR)
        shutil.rmtree(ws, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, help="keep the offline handoff set (bundle, artifact, gate evidence) here")
    ap.add_argument("--json", action="store_true", help="print only the machine-readable evidence")
    ap.add_argument("--verify-bundle", type=Path, metavar="DIR", help="offline-verify an exported bundle and exit")
    ap.add_argument("--artifact", type=Path, help="with --verify-bundle: artifact file to bind to state_c_ref")
    ap.add_argument("--gate-evidence", type=Path, help="with --verify-bundle: gate_evidence.json sidecar")
    ap.add_argument("--expected-policy-sha3-512", help="with --verify-bundle: pinned policy digest")
    args = ap.parse_args(argv)

    if args.verify_bundle is not None:
        res = verify_bundle_offline(
            args.verify_bundle,
            artifact=args.artifact,
            gate_evidence=args.gate_evidence,
            expected_policy_sha3_512=args.expected_policy_sha3_512,
        )
        print(json.dumps(res, indent=2))
        return 0 if res["ok"] else 1

    t81_bin = find_t81_bin()
    quiet = (lambda *_a, **_k: None) if args.json else print
    if args.out is not None:
        out = args.out
        ev = run_demo(t81_bin, out, say=quiet)
    else:
        with tempfile.TemporaryDirectory(prefix="t81-gate-demo-out-") as td:
            ev = run_demo(t81_bin, Path(td), say=quiet)
    if args.json:
        print(json.dumps(ev, indent=2))
    ok = (
        ev["acts"]["1a_hash_not_allowlisted"]["live_unchanged"]
        and ev["acts"]["1b_tisc_gate_rejects"]["live_unchanged"]
        and ev["acts"]["2_commit"]["trit"] == 1
        and ev["acts"]["3_verify"]["genuine"]["ok"]
        and not ev["acts"]["3_verify"]["tampered"]["ok"]
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
