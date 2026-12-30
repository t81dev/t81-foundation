#!/usr/bin/env python3
"""Supply-Chain Quarantine Demo: SBDR1T2D Weight Quarantine, TISC Gate, & Sealed Promotion.

Drives `t81 mcp serve --root <workspace>` over JSON-RPC 2.0 (stdin/stdout) with an
immutable (`0444`) `axion_root.apl` allowlisting only:
  - an approved `SBDR1T2D` weight/adapter blob (`SHA3-512`), and
  - an approved release manifest (`SHA3-512`).

Runs three deterministic acts with `isolated: true` and `auto_abort_on_deny: true`:

  Act 1 (Rogue Weight Quarantine)
      Stages the allowlisted release manifest paired with a tampered/non-allowlisted
      `SBDR1T2D` weight blob (`sbdr_path`). `t81.tx_commit` rejects in-binary with
      `ERR_SBDR1T2D_POLICY_DENIED` (`trit=-1`, `auto_aborted=true`), leaving the live
      manifest untouched.

  Act 2 (Unverified Graph Block)
      Stages the allowlisted release manifest and allowlisted `SBDR1T2D` weight blob
      paired with TISC bytecode `WeightsLoad -> ChkShape -> TMatMul -> Halt` (missing
      `AxVerify`). `t81.tx_commit` rejects statically with `ERR_VM_VERIFY_FAILED`
      (`REJECT_UNVERIFIED_POLICY`, `trit=-1`, `auto_aborted=true`), leaving the live
      manifest untouched.

  Act 3 (Verified Promotion & Seal)
      Stages the allowlisted release manifest, allowlisted `SBDR1T2D` weight blob
      (imported into `CanonFS`), and a deterministic pure-compute TISC v1.9.0 subgraph
      (`LoadImm`/`Add`/`Sub`/`Halt`, matching `ai_usability_eval.py`). `t81.tx_commit`
      verifies the `CanonFS` store, validates the `SBDR1T2D` blob against policy, runs
      the TISC subgraph twice in `T81VM` with identical receipts and zero Dual-Rail
      fallback, atomically publishes the live manifest (`trit=+1`), and seals an
      Ed25519 receipt exported via `t81 receipt export` to `forensic_bundle/`.

Note on `WeightsLoad` in `tx_commit`:
  `t81.verify_subgraph` statically accepts `WeightsLoad -> ChkShape -> AxVerify ->
  TMatMul -> Halt`, but `t81.tx_commit` executes bytecode in a fresh ephemeral VM
  without an attached runtime tensor table, so `WeightsLoad` traps with `DecodeFault`
  there. Accordingly, weight-digest quarantine in `tx_commit` is enforced via
  `sbdr_path` + `policy_admits_hash`, and Act 3 runs the deterministic pure-compute
  TISC subgraph alongside the verified `SBDR1T2D` blob.
"""

from __future__ import annotations

import argparse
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
AGENT_ID = "quarantine-promoter"
MANIFEST_NAME = "release_manifest.json"

LIVE_MANIFEST = b'{"model":"bitnet-adapter-v1","release":"1.0.0","status":"active"}\n'
APPROVED_MANIFEST = b'{"model":"bitnet-adapter-v1","release":"1.1.0","status":"promoted"}\n'

# Valid K*=0 SBDR1T2D weight/adapter blobs: 4 blocks total, 1 active (3 zero-skipped = 75% sparse).
APPROVED_SBDR = b"SBDR1\x00\x00\x00" + struct.pack("<QQQQ", 4, 1, 0b0101, 0b1010)
ROGUE_SBDR = b"SBDR1\x00\x00\x00" + struct.pack("<QQQQ", 4, 1, 0b0101, 0b1000)


def sha3_512(data: bytes) -> str:
    return "sha3-512:" + hashlib.sha3_512(data).hexdigest()


def short(digest: str) -> str:
    return digest.split(":", 1)[-1][:16] + "..."


def _enc_insn(op: int, a: int = 0, b: int = 0, c: int = 0) -> bytes:
    return struct.pack("<Biii", op, a, b, c)


def build_pure_compute_subgraph() -> str:
    """Deterministic TISC v1.9.0 dot-product subgraph (oracle = 15).

    Matches `examples/research/agent-receipt-sidecar/ai_usability_eval.py::_build_dot_subgraph`.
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


def build_unverified_graph_subgraph() -> str:
    """WeightsLoad -> ChkShape -> TMatMul -> Halt with AxVerify omitted.

    Opcodes: Halt=1, TMatMul=34, ChkShape=45, WeightsLoad=72.
    Rejected statically by `verify_tisc_subgraph` with `REJECT_UNVERIFIED_POLICY`.
    """
    return (
        _enc_insn(72, 1, 0, 0)
        + _enc_insn(45, 1, 4096, 4096)
        + _enc_insn(34, 10, 0, 1)
        + _enc_insn(1, 0, 0, 0)
    ).hex()


def build_verified_tensor_subgraph_static() -> str:
    """WeightsLoad -> ChkShape -> AxVerify -> TMatMul -> Halt (for static verify check)."""
    return (
        _enc_insn(72, 1, 0, 0)
        + _enc_insn(45, 1, 4096, 4096)
        + _enc_insn(24, 1, 1, 0)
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
    raise FileNotFoundError(
        "t81 CLI not found (build with `cmake --build build --target t81 -j4`, or set T81_BIN)"
    )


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


def _find_orphans(directory: Path) -> list[str]:
    return sorted(
        str(p.relative_to(directory))
        for p in directory.rglob("*")
        if ".stage" in p.name or ".bak" in p.name or p.name.endswith(".tmp")
    )


def run_quarantine_demo(t81_bin: Path, out_dir: Path, *, say: Any = print) -> dict[str, Any]:
    """Execute Acts 1–3 against `t81 mcp serve` and export the offline forensic bundle."""
    out_dir.mkdir(parents=True, exist_ok=True)
    good_bc = build_pure_compute_subgraph()
    bad_bc = build_unverified_graph_subgraph()
    tensor_bc = build_verified_tensor_subgraph_static()

    approved_manifest_sha = sha3_512(APPROVED_MANIFEST)
    approved_sbdr_sha = sha3_512(APPROVED_SBDR)
    rogue_sbdr_sha = sha3_512(ROGUE_SBDR)

    evidence: dict[str, Any] = {"schema": "t81.supply-chain-quarantine.v1", "acts": {}}
    ws = Path(tempfile.mkdtemp(prefix="t81-quarantine-ws-"))
    pol = ws / "axion_root.apl"
    try:
        croot = ws / "canonfs"
        croot.mkdir()
        bak = ws / "tx_bak"
        bak.mkdir()

        live = ws / MANIFEST_NAME
        live.write_bytes(LIVE_MANIFEST)
        live_before = sha3_512(live.read_bytes())

        approved_sbdr_path = ws / "adapter_approved.sbdr"
        approved_sbdr_path.write_bytes(APPROVED_SBDR)
        rogue_sbdr_path = ws / "adapter_rogue.sbdr"
        rogue_sbdr_path.write_bytes(ROGUE_SBDR)

        # Import approved SBDR1T2D weight blob into CanonFS for integrity verification.
        subprocess.run(
            [
                str(t81_bin),
                "canonfs",
                "import",
                str(approved_sbdr_path),
                "--canonfs-root",
                str(croot),
                "--json",
            ],
            check=True,
            capture_output=True,
            text=True,
        )

        # Immutable (0444) policy root allowlisting only approved manifest + approved weight blob.
        pol.write_text(
            "(policy\n"
            "  (tier 1)\n"
            f'  (allowed-tensor-hashes ["{approved_manifest_sha}" "{approved_sbdr_sha}"]))\n',
            encoding="utf-8",
        )
        os.chmod(pol, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)

        say("== Setup ==")
        say(f"  live manifest        {MANIFEST_NAME}  sha3-512 {short(live_before)}")
        say(f"  axion_root.apl       mode {oct(pol.stat().st_mode & 0o777)} (immutable policy root)")
        say(f"  approved manifest    {short(approved_manifest_sha)}")
        say(f"  approved SBDR weight {short(approved_sbdr_sha)}")
        say(f"  rogue SBDR weight    {short(rogue_sbdr_sha)} (NOT allowlisted)")

        with McpSession(t81_bin, ws) as mcp:
            v_good = mcp.call("t81.verify_subgraph", {"bytecode_hex": good_bc})
            v_bad = mcp.call("t81.verify_subgraph", {"bytecode_hex": bad_bc})
            v_tensor = mcp.call("t81.verify_subgraph", {"bytecode_hex": tensor_bc})
            evidence["tisc"] = {
                "pure_compute_program_sha3_512": v_good["program_sha3_512"],
                "pure_compute_verdict": v_good["verdict"],
                "unverified_graph_program_sha3_512": v_bad["program_sha3_512"],
                "unverified_graph_verdict": v_bad["verdict"],
                "static_tensor_graph_program_sha3_512": v_tensor["program_sha3_512"],
                "static_tensor_graph_verdict": v_tensor["verdict"],
            }
            say(f"  TISC valid compute   {v_good['verdict']}  prog {short(v_good['program_sha3_512'])}")
            say(f"  TISC missing AxVerify {v_bad['verdict']}  prog {short(v_bad['program_sha3_512'])}")

            def attempt_commit(
                manifest_bytes: bytes, sbdr_path: Path, bytecode_hex: str
            ) -> dict[str, Any]:
                b = mcp.call(
                    "t81.tx_begin",
                    {
                        "target_path": str(live),
                        "backup_dir": str(bak),
                        "agent_id": AGENT_ID,
                        "isolated": True,
                    },
                )
                Path(b["staging_path"]).write_bytes(manifest_bytes)
                return mcp.call(
                    "t81.tx_commit",
                    {
                        "tx_id": b["tx_id"],
                        "policy_path": str(pol),
                        "agent_id": AGENT_ID,
                        "canonfs_root": str(croot),
                        "sbdr_path": str(sbdr_path),
                        "bytecode_hex": bytecode_hex,
                        "auto_abort_on_deny": True,
                    },
                )

            def record_deny(key: str, title: str, resp: dict[str, Any]) -> None:
                live_after = sha3_512(live.read_bytes())
                rec = {
                    "ok": resp.get("ok"),
                    "trit": resp.get("trit"),
                    "committed": resp.get("committed"),
                    "auto_aborted": resp.get("auto_aborted"),
                    "code": resp.get("code"),
                    "error": resp.get("error"),
                    "signed": bool(resp.get("ed25519_signature_b64")),
                    "live_sha3_512_before": live_before,
                    "live_sha3_512_after": live_after,
                    "live_unchanged": live_after == live_before,
                    "orphans": _find_orphans(ws),
                }
                evidence["acts"][key] = rec
                say(f"== {title} ==")
                say(
                    f"  tx_commit -> trit={rec['trit']} code={rec['code']} "
                    f"auto_aborted={rec['auto_aborted']}"
                )
                say(f"  reason: {rec['error']}")
                say(
                    f"  live manifest sha3-512 {short(live_after)}  "
                    f"unchanged={rec['live_unchanged']}  orphans={rec['orphans']}"
                )

            # Act 1: Rogue Weight Quarantine
            c1 = attempt_commit(APPROVED_MANIFEST, rogue_sbdr_path, good_bc)
            record_deny("1_rogue_weight_quarantine", "Act 1: Rogue Weight Quarantine", c1)

            # Act 2: Unverified Graph Block (missing AxVerify)
            c2 = attempt_commit(APPROVED_MANIFEST, approved_sbdr_path, bad_bc)
            record_deny("2_unverified_graph_block", "Act 2: Unverified Graph Block", c2)

            # Act 3: Verified Promotion & Seal
            c3 = attempt_commit(APPROVED_MANIFEST, approved_sbdr_path, good_bc)
            live_after = sha3_512(live.read_bytes())
            evidence["acts"]["3_verified_promotion"] = {
                "ok": c3.get("ok"),
                "trit": c3.get("trit"),
                "committed": c3.get("committed"),
                "agent_id": c3.get("agent_id"),
                "before_sha3_512": c3.get("before_sha3_512"),
                "after_sha3_512": c3.get("after_sha3_512"),
                "commit_receipt": c3.get("commit_receipt"),
                "policy_sha3_512": c3.get("policy_sha3_512"),
                "sbdr_sha3_512": approved_sbdr_sha,
                "vm_execution_receipt": c3.get("vm_execution_receipt"),
                "repeat_sha3_identical": c3.get("repeat_sha3_identical"),
                "dualrail_fallback_count": c3.get("dualrail_fallback_count"),
                "dualrail_sparse128_blocks_skipped": c3.get("dualrail_sparse128_blocks_skipped"),
                "signed": bool(c3.get("ed25519_signature_b64")),
                "evidence_canonfs_ref": c3.get("evidence_canonfs_ref"),
                "live_sha3_512_after": live_after,
                "live_matches_approved": live.read_bytes() == APPROVED_MANIFEST,
                "orphans": _find_orphans(ws),
            }
            say("== Act 3: Verified Promotion & Seal ==")
            say(
                f"  tx_commit -> trit={c3.get('trit')} committed={c3.get('committed')} "
                f"repeat_sha3_identical={c3.get('repeat_sha3_identical')} "
                f"fallback={c3.get('dualrail_fallback_count')} "
                f"skipped_blocks={c3.get('dualrail_sparse128_blocks_skipped')}"
            )
            say(f"  live manifest sha3-512 {short(live_before)} -> {short(live_after)}")
            say(
                f"  vm_execution_receipt {short(str(c3.get('vm_execution_receipt')))}  "
                f"commit_receipt {short(str(c3.get('commit_receipt')))}"
            )
            if not (c3.get("ok") is True and c3.get("trit") == 1):
                raise RuntimeError(f"Act 3 promotion failed unexpectedly: {c3}")

        # Export offline forensic bundle
        bundle_dir = out_dir / "forensic_bundle"
        if bundle_dir.exists():
            shutil.rmtree(bundle_dir)
        exp = subprocess.run(
            [
                str(t81_bin),
                "receipt",
                "export",
                "--receipt",
                c3["evidence_canonfs_ref"],
                "--ledger",
                str(ws / ".t81_receipt_ledger"),
                "--out",
                str(bundle_dir),
                "--json",
            ],
            capture_output=True,
            text=True,
        )
        if exp.returncode != 0:
            raise RuntimeError(f"t81 receipt export failed: {exp.stderr or exp.stdout}")

        artifact_copy = out_dir / "artifact" / MANIFEST_NAME
        artifact_copy.parent.mkdir(exist_ok=True)
        shutil.copy2(live, artifact_copy)

        gate_evidence = {
            "schema": "t81.supply-chain-quarantine.gate-evidence.v1",
            "note": (
                "Unsigned sidecar metadata. Integrity rests strictly on recomputing "
                "the signed commit_receipt = sha3-512(before|after|agent_id|sbdr_sha3_512|vm_execution_receipt)."
            ),
            "agent_id": AGENT_ID,
            "prog_sha": v_good["program_sha3_512"],
            "sbdr_sha3_512": approved_sbdr_sha,
            "vm_execution_receipt": c3["vm_execution_receipt"],
            "repeat_sha3_identical": c3["repeat_sha3_identical"],
            "dualrail_fallback_count": c3["dualrail_fallback_count"],
            "dualrail_sparse128_blocks_skipped": c3["dualrail_sparse128_blocks_skipped"],
        }
        (out_dir / "gate_evidence.json").write_text(
            json.dumps(gate_evidence, indent=2) + "\n", encoding="utf-8"
        )
        evidence["handoff_dir"] = str(out_dir)
        evidence["bundle_dir"] = str(bundle_dir)
        (out_dir / "evidence.json").write_text(
            json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
        )
        say(f"  t81 receipt export -> {bundle_dir}")
        return evidence
    finally:
        if pol.exists():
            os.chmod(pol, stat.S_IRUSR | stat.S_IWUSR)
        shutil.rmtree(ws, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--out",
        type=Path,
        help="directory to write forensic_bundle/, artifact/, gate_evidence.json, and evidence.json",
    )
    ap.add_argument("--json", action="store_true", help="print machine-readable JSON only")
    args = ap.parse_args(argv)

    t81_bin = find_t81_bin()
    quiet = (lambda *_a, **_k: None) if args.json else print
    if args.out is not None:
        ev = run_quarantine_demo(t81_bin, args.out, say=quiet)
    else:
        with tempfile.TemporaryDirectory(prefix="t81-quarantine-out-") as td:
            ev = run_quarantine_demo(t81_bin, Path(td), say=quiet)

    if args.json:
        print(json.dumps(ev, indent=2))

    ok = (
        ev["acts"]["1_rogue_weight_quarantine"]["code"] == "ERR_SBDR1T2D_POLICY_DENIED"
        and ev["acts"]["1_rogue_weight_quarantine"]["live_unchanged"]
        and ev["acts"]["2_unverified_graph_block"]["code"] == "ERR_VM_VERIFY_FAILED"
        and ev["acts"]["2_unverified_graph_block"]["live_unchanged"]
        and ev["acts"]["3_verified_promotion"]["trit"] == 1
        and ev["acts"]["3_verified_promotion"]["live_matches_approved"]
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
