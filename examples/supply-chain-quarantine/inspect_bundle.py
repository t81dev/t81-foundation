#!/usr/bin/env python3
"""Zero-Dependency Offline Receipt Bundle Inspector (Terminal + Single-File HTML).

Reads a `t81 receipt export` directory (`bundle.json`, `receipt_raw.json`,
`manifest.sha3-512`) plus optional `gate_evidence.json` sidecar, performs offline
SHA3-512 + Ed25519 verification (via `stranger_proof.verify_forensic_bundle` when
the `t81` Python wheel is installed, or OpenSSL 3 Ed25519 fallback), prints a
concise terminal summary, and optionally renders a self-contained HTML audit card.

Usage:
    python3 examples/supply-chain-quarantine/inspect_bundle.py <bundle_dir> [--html report.html]
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def _sha3_512(data: bytes) -> str:
    return "sha3-512:" + hashlib.sha3_512(data).hexdigest()


def _short(val: str | None) -> str:
    if not val:
        return "(none)"
    s = val.split(":", 1)[-1]
    return (s[:16] + "..." + s[-8:]) if len(s) > 28 else val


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


def _verify_via_stranger_proof(bundle_dir: Path) -> dict[str, Any] | None:
    """Use `ffi/python/t81/examples/stranger_proof.py::verify_forensic_bundle` if `t81` is installed."""
    try:
        import t81  # type: ignore  # noqa: F401
    except ImportError:
        return None
    sp_dir = ROOT / "ffi" / "python" / "t81" / "examples"
    if str(sp_dir) not in sys.path:
        sys.path.insert(0, str(sp_dir))
    try:
        import stranger_proof  # type: ignore

        res = stranger_proof.verify_forensic_bundle(bundle_dir)
        return {
            "manifest_ok": bool(res.get("manifest_ok")),
            "raw_ref_ok": bool(res.get("raw_sha3_512_ok")),
            "ed25519_ok": bool(res.get("ed25519_dag_ok")),
            "verifier": "stranger_proof (t81.verify_dag)",
            "error_code": str(res.get("ed25519_error_code") or ""),
        }
    except Exception:
        return None


def _verify_ed25519_openssl(payload_json: str, sig_b64: str, pub_pem: str) -> tuple[bool, str]:
    openssl = shutil.which("openssl")
    if openssl is None:
        return False, "ERR_NO_ED25519_VERIFIER"
    with tempfile.TemporaryDirectory(prefix="t81-inspect-verify-") as td:
        p = Path(td)
        (p / "pub.pem").write_text(pub_pem, encoding="utf-8")
        (p / "msg.bin").write_bytes(payload_json.encode("utf-8"))
        try:
            (p / "sig.bin").write_bytes(base64.b64decode(sig_b64, validate=True))
        except Exception:
            return False, "ERR_RECEIPT_VERIFY_FAILED"
        proc = subprocess.run(
            [
                openssl,
                "pkeyutl",
                "-verify",
                "-pubin",
                "-inkey",
                str(p / "pub.pem"),
                "-rawin",
                "-in",
                str(p / "msg.bin"),
                "-sigfile",
                str(p / "sig.bin"),
            ],
            capture_output=True,
        )
        return (
            proc.returncode == 0,
            "openssl-ed25519" if proc.returncode == 0 else "ERR_RECEIPT_VERIFY_FAILED",
        )


def inspect_bundle(bundle_dir: Path, *, gate_evidence_path: Path | None = None) -> dict[str, Any]:
    """Verify and extract structured audit fields from a `t81 receipt export` bundle."""
    bundle_dir = bundle_dir.resolve()
    failures: list[str] = []

    try:
        bundle_bytes = (bundle_dir / "bundle.json").read_bytes()
        raw_bytes = (bundle_dir / "receipt_raw.json").read_bytes()
        manifest_text = (bundle_dir / "manifest.sha3-512").read_text(encoding="utf-8")
        raw_text = raw_bytes.decode("utf-8")
        bundle_obj = _loads_strict_json(bundle_bytes.decode("utf-8"))
        raw_obj = _loads_strict_json(raw_text)
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        return {
            "ok": False,
            "status": "FAIL",
            "failures": ["ERR_BUNDLE_UNREADABLE"],
            "error": str(exc),
            "bundle_dir": str(bundle_dir),
            "signed": {},
            "sidecar": None,
            "checks": {
                "manifest_ok": False,
                "raw_ref_ok": False,
                "ed25519_ok": False,
                "transitive_gate_binding_ok": None,
            },
            "ed25519_verifier": "none",
        }

    # Prefer stranger_proof (t81.verify_dag) when wheel is available, else stdlib + OpenSSL 3.
    sp = _verify_via_stranger_proof(bundle_dir)
    if sp is not None:
        manifest_ok = sp["manifest_ok"]
        raw_ref_ok = sp["raw_ref_ok"]
        ed25519_ok = sp["ed25519_ok"]
        verifier = sp["verifier"]
    else:
        manifest_map = {
            parts[1]: parts[0]
            for parts in (ln.split() for ln in manifest_text.splitlines() if ln.strip())
            if len(parts) == 2
        }
        manifest_ok = (
            manifest_map.get("bundle.json") == _sha3_512(bundle_bytes)
            and manifest_map.get("receipt_raw.json") == _sha3_512(raw_bytes)
        )
        raw_ref_ok = bundle_obj.get("raw_sha3_512") == _sha3_512(raw_bytes)
        sig_b64 = raw_obj.get("ed25519_signature_b64", "")
        pub_pem = raw_obj.get("public_key_pem", "")
        if not sig_b64 or not pub_pem:
            ed25519_ok = False
            verifier = "missing-signature"
            failures.append("ERR_MISSING_SIGNATURE")
        else:
            try:
                payload_json = _extract_canonical_payload(raw_text)
                ed25519_ok, verifier = _verify_ed25519_openssl(payload_json, sig_b64, pub_pem)
            except ValueError:
                ed25519_ok = False
                verifier = "payload-slice-error"

    if not manifest_ok:
        failures.append("ERR_MANIFEST_DIGEST_MISMATCH")
    if not raw_ref_ok:
        failures.append("ERR_BUNDLE_RECEIPT_LINK_MISMATCH")
    if not ed25519_ok and "ERR_MISSING_SIGNATURE" not in failures:
        failures.append("ERR_RECEIPT_VERIFY_FAILED")

    payload = raw_obj.get("payload", {}) if isinstance(raw_obj, dict) else {}
    authority = payload.get("authority", {})
    evidence = payload.get("evidence", {})
    meaning = payload.get("meaning", {})

    signed = {
        "receipt_canonfs_ref": bundle_obj.get("receipt_canonfs_ref", ""),
        "agent_id": meaning.get("agent_id", ""),
        "action_type": meaning.get("action_type", ""),
        "tx_id": meaning.get("tx_id", ""),
        "policy_sha3_512": authority.get("policy_sha3_512", ""),
        "verdict": authority.get("verdict", ""),
        "before_sha3_512": evidence.get("before_sha3_512", ""),
        "after_sha3_512": evidence.get("after_sha3_512", ""),
        "commit_receipt": evidence.get("commit_receipt", ""),
        "reproducibility_class": evidence.get("reproducibility_class", ""),
        "transition_verdict_trit": evidence.get("transition_verdict_trit"),
    }

    # Optional unsigned gate_evidence.json sidecar (explicit path or sibling of bundle_dir).
    ge_path = gate_evidence_path
    if ge_path is None:
        sibling = bundle_dir.parent / "gate_evidence.json"
        if sibling.is_file():
            ge_path = sibling

    sidecar: dict[str, Any] | None = None
    gate_binding_ok: bool | None = None
    if ge_path is not None and ge_path.is_file():
        try:
            ge = _loads_strict_json(ge_path.read_text(encoding="utf-8"))
            parts = [signed["before_sha3_512"], signed["after_sha3_512"], signed["agent_id"]]
            if ge.get("sbdr_sha3_512"):
                parts.append(str(ge["sbdr_sha3_512"]))
            if ge.get("vm_execution_receipt"):
                parts.append(str(ge["vm_execution_receipt"]))
            recomputed = _sha3_512("|".join(parts).encode("utf-8"))
            gate_binding_ok = recomputed == signed["commit_receipt"]
            if not gate_binding_ok:
                failures.append("ERR_GATE_BINDING_MISMATCH")
            sidecar = {
                "path": str(ge_path),
                "prog_sha": ge.get("prog_sha") or ge.get("program_sha3_512", ""),
                "sbdr_sha3_512": ge.get("sbdr_sha3_512", ""),
                "vm_execution_receipt": ge.get("vm_execution_receipt", ""),
                "repeat_sha3_identical": ge.get("repeat_sha3_identical"),
                "dualrail_fallback_count": ge.get("dualrail_fallback_count"),
                "dualrail_sparse128_blocks_skipped": ge.get("dualrail_sparse128_blocks_skipped"),
                "transitive_commit_receipt_match": gate_binding_ok,
            }
        except (OSError, ValueError) as exc:
            gate_binding_ok = False
            failures.append("ERR_GATE_EVIDENCE_UNREADABLE")
            sidecar = {"path": str(ge_path), "error": str(exc)}

    ok = len(failures) == 0
    return {
        "ok": ok,
        "status": "PASS" if ok else "FAIL",
        "failures": failures,
        "bundle_dir": str(bundle_dir),
        "ed25519_verifier": verifier,
        "checks": {
            "manifest_ok": manifest_ok,
            "raw_ref_ok": raw_ref_ok,
            "ed25519_ok": ed25519_ok,
            "transitive_gate_binding_ok": gate_binding_ok,
        },
        "signed": signed,
        "sidecar": sidecar,
    }


def render_terminal(report: dict[str, Any]) -> str:
    chk = report["checks"]
    s = report["signed"]
    sc = report["sidecar"]
    lines = [
        f"T81 Offline Receipt Inspector — {report['status']}",
        f"  Bundle:         {report['bundle_dir']}",
        f"  Ed25519 Check:  {'PASS' if chk['ed25519_ok'] else 'FAIL'} ({report['ed25519_verifier']})",
        f"  Manifest Check: {'PASS' if chk['manifest_ok'] else 'FAIL'}  |  Bundle->Raw Link: {'PASS' if chk['raw_ref_ok'] else 'FAIL'}",
    ]
    if report["failures"]:
        lines.append(f"  Failures:       {', '.join(report['failures'])}")
    if s:
        lines.extend(
            [
                "  --- Cryptographically Signed Payload (Ed25519) ---",
                f"  agent_id:       {s.get('agent_id')}",
                f"  policy_sha3_512:{s.get('policy_sha3_512')}",
                f"  before_sha3_512:{_short(s.get('before_sha3_512'))}",
                f"  after_sha3_512: {_short(s.get('after_sha3_512'))}",
                f"  commit_receipt: {_short(s.get('commit_receipt'))}",
                f"  verdict / trit: {s.get('verdict')} / {s.get('transition_verdict_trit')}",
            ]
        )
    if sc is not None:
        lines.extend(
            [
                "  --- Unsigned Sidecar Metadata (Transitively Bound via commit_receipt) ---",
                f"  gate_binding:   {'PASS' if chk['transitive_gate_binding_ok'] else 'FAIL'}",
                f"  prog_sha:       {_short(sc.get('prog_sha'))}",
                f"  sbdr_sha3_512:  {_short(sc.get('sbdr_sha3_512'))}",
                f"  vm_exec_receipt:{_short(sc.get('vm_execution_receipt'))}",
                f"  repeat_sha3:    {sc.get('repeat_sha3_identical')}  |  fallback_count: {sc.get('dualrail_fallback_count')}",
            ]
        )
    lines.append(
        "  Scope: Signed fields prove integrity under the producer key only; "
        "sidecar fields (prog_sha, repeat_sha3, fallback_count) are unsigned metadata."
    )
    return "\n".join(lines)


def render_html(report: dict[str, Any]) -> str:
    esc = html.escape
    ok = bool(report["ok"])
    badge_bg = "#14532d" if ok else "#7f1d1d"
    badge_fg = "#dcfce7" if ok else "#fee2e2"
    chk = report["checks"]
    s = report["signed"]
    sc = report["sidecar"]

    def pill(val: bool | None) -> str:
        if val is True:
            return '<span class="pill ok">PASS</span>'
        if val is False:
            return '<span class="pill fail">FAIL</span>'
        return '<span class="pill muted">N/A</span>'

    failures_html = (
        f'<p class="fail-list"><strong>Failures:</strong> {esc(", ".join(report["failures"]))}</p>'
        if report["failures"]
        else ""
    )

    if sc is not None:
        sidecar_rows = f"""
      <tr><th>Transitive Binding</th><td>{pill(chk['transitive_gate_binding_ok'])} <code>sha3-512(before|after|agent_id|sbdr|vm_receipt) == commit_receipt</code></td></tr>
      <tr><th>prog_sha (TISC)</th><td><code>{esc(str(sc.get('prog_sha', '')))}</code></td></tr>
      <tr><th>sbdr_sha3_512</th><td><code>{esc(str(sc.get('sbdr_sha3_512', '')))}</code></td></tr>
      <tr><th>vm_execution_receipt</th><td><code>{esc(str(sc.get('vm_execution_receipt', '')))}</code></td></tr>
      <tr><th>repeat_sha3_identical</th><td><code>{esc(str(sc.get('repeat_sha3_identical')))}</code></td></tr>
      <tr><th>dualrail_fallback_count</th><td><code>{esc(str(sc.get('dualrail_fallback_count')))}</code></td></tr>
"""
    else:
        sidecar_rows = '<tr><td colspan="2" class="muted">No gate_evidence.json sidecar provided.</td></tr>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>T81 Offline Receipt Audit Card — {esc(report['status'])}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 24px; }}
  .card {{ max-width: 920px; margin: 0 auto; background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 24px; }}
  .header {{ display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid #334155; padding-bottom: 14px; margin-bottom: 16px; }}
  .badge {{ background: {badge_bg}; color: {badge_fg}; font-weight: 700; padding: 6px 14px; border-radius: 999px; font-size: 14px; letter-spacing: 0.05em; }}
  .banner {{ background: #172554; border-left: 4px solid #60a5fa; padding: 12px 14px; border-radius: 6px; font-size: 13px; margin-bottom: 18px; color: #dbeafe; }}
  h1 {{ font-size: 20px; margin: 0; }}
  h2 {{ font-size: 14px; text-transform: uppercase; letter-spacing: 0.06em; color: #94a3b8; margin: 20px 0 8px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid #334155; vertical-align: top; }}
  th {{ width: 220px; color: #cbd5e1; font-weight: 600; }}
  code {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; word-break: break-all; color: #f8fafc; }}
  .pill {{ display: inline-block; padding: 2px 8px; border-radius: 4px; font-weight: 600; font-size: 11px; }}
  .pill.ok {{ background: #14532d; color: #bbf7d0; }}
  .pill.fail {{ background: #7f1d1d; color: #fecaca; }}
  .pill.muted {{ background: #334155; color: #cbd5e1; }}
  .fail-list {{ background: #450a0a; border: 1px solid #991b1b; padding: 10px 12px; border-radius: 6px; color: #fecaca; font-size: 13px; }}
  .muted {{ color: #94a3b8; }}
</style>
</head>
<body>
  <div class="card">
    <div class="header">
      <h1>T81 Offline Forensic Receipt Audit Card</h1>
      <span class="badge">{esc(report['status'])}</span>
    </div>
    <div class="banner">
      <strong>Scope Boundary (Signed vs. Unsigned):</strong>
      The Ed25519 signature covers <code>agent_id</code>, <code>policy_sha3_512</code>,
      <code>before_sha3_512</code>, <code>after_sha3_512</code>, and <code>commit_receipt</code>
      inside <code>receipt_raw.json</code>. Sidecar fields (<code>prog_sha</code>,
      <code>repeat_sha3_identical</code>, <code>dualrail_fallback_count</code>) are
      <em>unsigned metadata</em>; only <code>vm_execution_receipt</code> and
      <code>sbdr_sha3_512</code> are transitively bound via <code>commit_receipt</code>.
      Signature validity establishes integrity under the producer key, not truth of provenance.
    </div>
    {failures_html}
    <h2>1. Offline Cryptographic Verification</h2>
    <table>
      <tr><th>Manifest SHA3-512</th><td>{pill(chk['manifest_ok'])}</td></tr>
      <tr><th>Bundle &rarr; Receipt Link</th><td>{pill(chk['raw_ref_ok'])}</td></tr>
      <tr><th>Ed25519 Signature</th><td>{pill(chk['ed25519_ok'])} <span class="muted">({esc(report['ed25519_verifier'])})</span></td></tr>
      <tr><th>Receipt CanonFS Ref</th><td><code>{esc(str(s.get('receipt_canonfs_ref', '')))}</code></td></tr>
    </table>
    <h2>2. Cryptographically Signed Commit Payload</h2>
    <table>
      <tr><th>agent_id</th><td><code>{esc(str(s.get('agent_id', '')))}</code></td></tr>
      <tr><th>policy_sha3_512</th><td><code>{esc(str(s.get('policy_sha3_512', '')))}</code></td></tr>
      <tr><th>before_sha3_512</th><td><code>{esc(str(s.get('before_sha3_512', '')))}</code></td></tr>
      <tr><th>after_sha3_512</th><td><code>{esc(str(s.get('after_sha3_512', '')))}</code></td></tr>
      <tr><th>commit_receipt</th><td><code>{esc(str(s.get('commit_receipt', '')))}</code></td></tr>
      <tr><th>Verdict / Trit</th><td><code>{esc(str(s.get('verdict', '')))} / {esc(str(s.get('transition_verdict_trit', '')))}</code></td></tr>
    </table>
    <h2>3. Transitive VM Execution &amp; Weight Gate Evidence (Unsigned Sidecar)</h2>
    <table>
      {sidecar_rows}
    </table>
  </div>
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("bundle_dir", type=Path, help="path to exported forensic_bundle/ directory")
    ap.add_argument("--gate-evidence", type=Path, help="optional path to gate_evidence.json")
    ap.add_argument("--html", type=Path, metavar="REPORT.html", help="write single-file HTML card")
    ap.add_argument("--json", action="store_true", help="print JSON report instead of terminal summary")
    args = ap.parse_args(argv)

    report = inspect_bundle(args.bundle_dir, gate_evidence_path=args.gate_evidence)
    if args.html is not None:
        args.html.parent.mkdir(parents=True, exist_ok=True)
        args.html.write_text(render_html(report), encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(render_terminal(report))
        if args.html is not None:
            print(f"  HTML audit card written to: {args.html}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
