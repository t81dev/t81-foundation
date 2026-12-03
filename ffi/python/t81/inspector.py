#!/usr/bin/env python3
"""Local-first Receipt & Airlock Inspector for T81 Foundation.

Inspects CanonFS `.t81_receipt_ledger` stores and exported RFC-00D4 forensic
bundles offline using the native C++23 `t81 receipt inspect` verifier (SHA3-512
content integrity + RFC 8032 Ed25519 signatures), surfacing `{-1, 0, +1}`
verdicts, parent receipt lineage, and `trit = 0` CanonFS quarantine manifests.

Zero external dependencies beyond Python stdlib and the bundled `t81` CLI.

Usage:
  python -m t81.inspector --ledger ./.t81_receipt_ledger
  python -m t81.inspector --ledger ./.t81_receipt_ledger --html ./airlock_report.html
  python -m t81.inspector --bundle ./forensic_bundle --json
  python -m t81.inspector --ledger ./.t81_receipt_ledger --quarantine <64-hex> --dump-out ./review
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

import t81


def _loads_strict_json(raw: str) -> Any:
    def _no_dupes(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for k, v in pairs:
            if k in obj:
                raise ValueError(f"duplicate JSON key '{k}' in receipt inspector output")
            obj[k] = v
        return obj

    return json.loads(raw, object_pairs_hook=_no_dupes)


def _resolve_cli(cli_bin: str | Path | None = None) -> Path:
    if cli_bin is not None:
        return Path(cli_bin)
    return t81.cli_path()


def _run_inspect_cmd(args: list[str], *, cli_bin: str | Path | None = None) -> dict[str, Any]:
    cli = _resolve_cli(cli_bin)
    proc = subprocess.run(
        [str(cli), "receipt", "inspect", *args, "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    stdout = proc.stdout.strip()
    if stdout.startswith("{"):
        data = _loads_strict_json(stdout)
        data.setdefault("exit_code", proc.returncode)
        return data
    return {
        "ok": False,
        "exit_code": proc.returncode,
        "error": proc.stderr.strip() or stdout or f"t81 receipt inspect exited with {proc.returncode}",
    }


def inspect_ledger(
    ledger_dir: str | Path,
    *,
    receipt_ref: str | None = None,
    quarantine_ref: str | None = None,
    dump_out: str | Path | None = None,
    cli_bin: str | Path | None = None,
) -> dict[str, Any]:
    """Inspect a persistent CanonFS `.t81_receipt_ledger` directory offline."""
    args = ["--ledger", str(ledger_dir)]
    if receipt_ref:
        args.extend(["--receipt", receipt_ref])
    if quarantine_ref:
        args.extend(["--quarantine", quarantine_ref])
    if dump_out:
        args.extend(["--dump-out", str(dump_out)])
    return _run_inspect_cmd(args, cli_bin=cli_bin)


def inspect_bundle(
    bundle_dir: str | Path,
    *,
    cli_bin: str | Path | None = None,
) -> dict[str, Any]:
    """Verify and inspect an exported RFC-00D4 forensic bundle offline."""
    return _run_inspect_cmd(["--bundle", str(bundle_dir)], cli_bin=cli_bin)


def _run_resolve_cmd(
    action: str,
    args: list[str],
    *,
    cli_bin: str | Path | None = None,
) -> dict[str, Any]:
    cli = _resolve_cli(cli_bin)
    proc = subprocess.run(
        [str(cli), "receipt", action, *args, "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    stdout = proc.stdout.strip()
    if stdout.startswith("{"):
        data = _loads_strict_json(stdout)
        data.setdefault("exit_code", proc.returncode)
        return data
    return {
        "ok": False,
        "exit_code": proc.returncode,
        "error": proc.stderr.strip() or stdout or f"t81 receipt {action} exited with {proc.returncode}",
    }


def approve_quarantine(
    quarantine_ref: str,
    root_dir: str | Path,
    *,
    ledger_dir: str | Path = ".t81_receipt_ledger",
    key_path: str | Path | None = None,
    approver: str | None = None,
    reason: str | None = None,
    require_distinct_approver: bool = False,
    cli_bin: str | Path | None = None,
) -> dict[str, Any]:
    """Atomically promote a pending trit=0 quarantine (0 -> +1) after CAS drift check."""
    args = [
        "--quarantine",
        str(quarantine_ref),
        "--root",
        str(root_dir),
        "--ledger",
        str(ledger_dir),
    ]
    if key_path is not None:
        args.extend(["--key", str(key_path)])
    if approver:
        args.extend(["--approver", approver])
    if reason:
        args.extend(["--reason", reason])
    if require_distinct_approver:
        args.append("--require-distinct-approver")
    return _run_resolve_cmd("approve", args, cli_bin=cli_bin)


def reject_quarantine(
    quarantine_ref: str,
    *,
    ledger_dir: str | Path = ".t81_receipt_ledger",
    key_path: str | Path | None = None,
    approver: str | None = None,
    reason: str | None = None,
    require_distinct_approver: bool = False,
    cli_bin: str | Path | None = None,
) -> dict[str, Any]:
    """Permanently reject a pending trit=0 quarantine (0 -> -1) with zero workspace mutation."""
    args = [
        "--quarantine",
        str(quarantine_ref),
        "--ledger",
        str(ledger_dir),
    ]
    if key_path is not None:
        args.extend(["--key", str(key_path)])
    if approver:
        args.extend(["--approver", approver])
    if reason:
        args.extend(["--reason", reason])
    if require_distinct_approver:
        args.append("--require-distinct-approver")
    return _run_resolve_cmd("reject", args, cli_bin=cli_bin)


def _short_hex(val: str | None, keep: int = 16) -> str:
    if not val:
        return "-"
    s = str(val)
    if s.startswith("sha3-512:"):
        return "sha3-512:" + s[9 : 9 + keep] + "..."
    return s[:keep] + ("..." if len(s) > keep else "")


def _trit_badge_html(trit: int, verdict: str) -> str:
    if trit == 1:
        cls = "trit-pos"
        label = f"+1 {html.escape(verdict or 'Allow')}"
    elif trit == 0:
        cls = "trit-zero"
        label = f"0 {html.escape(verdict or 'Defer')}"
    else:
        cls = "trit-neg"
        label = f"-1 {html.escape(verdict or 'Deny')}"
    return f'<span class="badge {cls}">{label}</span>'


def render_html_report(report: dict[str, Any]) -> str:
    """Render a self-contained, zero-CDN offline HTML Airlock Inspector report."""
    summary = report.get("summary", {})
    receipts = report.get("receipts", [])
    quarantines = {
        q.get("quarantine_canonfs_ref", ""): q for q in report.get("quarantines", [])
    }
    mode = html.escape(str(report.get("mode", "ledger")))
    source = html.escape(str(report.get("ledger", report.get("bundle", ""))))
    all_ok = bool(report.get("ok"))

    rows_html: list[str] = []
    for rec in receipts:
        trit = int(rec.get("trit", -1))
        verdict = str(rec.get("verdict", ""))
        verified = bool(rec.get("ed25519_verified"))
        sig_badge = (
            '<span class="badge sig-ok">Ed25519 OK</span>'
            if verified
            else '<span class="badge sig-fail">Ed25519 FAIL</span>'
        )
        qref = str(rec.get("quarantine_canonfs_ref") or "")
        qdetail = ""
        if qref and qref in quarantines:
            qobj = quarantines[qref]
            qentries = qobj.get("entries", [])
            qstate = str(qobj.get("resolution_state") or "pending")
            qchild = str(qobj.get("resolution_receipt_ref") or "")
            qstate_cls = (
                "trit-pos"
                if qstate == "approved"
                else ("trit-zero" if qstate == "pending" else "trit-neg")
            )
            qchild_html = (
                f" &middot; resolved by <code>{html.escape(_short_hex(qchild))}</code>"
                if qchild
                else ""
            )
            items = "".join(
                f"<li><code>{html.escape(str(e.get('relative_path', '')))}</code> "
                f"({int(e.get('size_bytes', 0))} B, blob "
                f"<code>{html.escape(_short_hex(e.get('blob_canonfs_ref')))}</code>)</li>"
                for e in qentries
            )
            qdetail = (
                f'<div class="quarantine-box"><strong>Quarantined (trit=0):</strong> '
                f'<code>{html.escape(_short_hex(qref))}</code> '
                f'<span class="badge {qstate_cls}">{html.escape(qstate.upper())}</span>'
                f"{qchild_html}<ul>{items}</ul></div>"
            )
        elif qref:
            qdetail = (
                f'<div class="quarantine-box"><strong>Quarantine Ref:</strong> '
                f'<code>{html.escape(_short_hex(qref))}</code></div>'
            )
        rows_html.append(
            "<tr>"
            f"<td>{_trit_badge_html(trit, verdict)}</td>"
            f"<td>{sig_badge}</td>"
            f"<td><code>{html.escape(str(rec.get('tx_id', '-')))}</code></td>"
            f"<td><code>{html.escape(str(rec.get('agent_id', '-')))}</code></td>"
            f"<td><code>{html.escape(str(rec.get('code', 'OK')))}</code>{qdetail}</td>"
            f"<td><code>{html.escape(_short_hex(rec.get('receipt_canonfs_ref')))}</code></td>"
            f"<td><code>{html.escape(_short_hex(rec.get('policy_sha3_512')))}</code></td>"
            f"<td><code>{html.escape(_short_hex(rec.get('parent_receipt_ref')))}</code></td>"
            "</tr>"
        )

    rows_joined = (
        "\n".join(rows_html)
        if rows_html
        else '<tr><td colspan="8" class="empty">No sealed receipts found.</td></tr>'
    )

    status_pill = (
        '<span class="badge sig-ok">ALL VERIFIED</span>'
        if all_ok
        else '<span class="badge sig-fail">VERIFICATION FAILED</span>'
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>T81 Receipt &amp; Airlock Inspector</title>
<style>
  :root {{
    color-scheme: dark;
    --bg: #0d1117; --card: #161b22; --border: #30363d; --fg: #e6edf3; --muted: #8b949e;
    --pos: #238636; --zero: #9e6a03; --neg: #da3633; --accent: #58a6ff;
  }}
  body {{ margin: 0; font-family: ui-sans-serif, system-ui, -apple-system, sans-serif;
         background: var(--bg); color: var(--fg); padding: 24px; line-height: 1.5; }}
  h1 {{ margin: 0 0 4px 0; font-size: 1.4rem; }}
  .sub {{ color: var(--muted); font-size: 0.9rem; margin-bottom: 20px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
          gap: 12px; margin-bottom: 20px; }}
  .kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: 8px;
         padding: 12px 14px; }}
  .kpi .label {{ color: var(--muted); font-size: 0.78rem; text-transform: uppercase; }}
  .kpi .val {{ font-size: 1.6rem; font-weight: 700; margin-top: 2px; }}
  table {{ width: 100%; border-collapse: collapse; background: var(--card);
          border: 1px solid var(--border); border-radius: 8px; overflow: hidden; }}
  th, td {{ padding: 10px 12px; border-bottom: 1px solid var(--border);
           text-align: left; font-size: 0.86rem; vertical-align: top; }}
  th {{ color: var(--muted); font-weight: 600; background: #1c2128; }}
  code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.82rem; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 999px;
           font-weight: 600; font-size: 0.78rem; color: #fff; white-space: nowrap; }}
  .trit-pos, .sig-ok {{ background: var(--pos); }}
  .trit-zero {{ background: var(--zero); }}
  .trit-neg, .sig-fail {{ background: var(--neg); }}
  .quarantine-box {{ margin-top: 6px; padding: 6px 8px; background: #1f1b10;
                    border: 1px solid var(--zero); border-radius: 6px; font-size: 0.8rem; }}
  .quarantine-box ul {{ margin: 4px 0 0 18px; padding: 0; }}
  .empty {{ text-align: center; color: var(--muted); padding: 24px; }}
</style>
</head>
<body>
  <h1>T81 Receipt &amp; Airlock Inspector {status_pill}</h1>
  <div class="sub">Mode: <code>{mode}</code> &middot; Source: <code>{source}</code> &middot; Offline RFC-00D4 Ed25519 + CanonFS SHA3-512 Verification</div>
  <div class="kpis">
    <div class="kpi"><div class="label">Total Receipts</div><div class="val">{int(summary.get('total_receipts', len(receipts)))}</div></div>
    <div class="kpi"><div class="label">+1 Allow</div><div class="val">{int(summary.get('allow_count', 0))}</div></div>
    <div class="kpi"><div class="label">0 Defer / Quarantine</div><div class="val">{int(summary.get('defer_count', 0))}</div></div>
    <div class="kpi"><div class="label">-1 Deny</div><div class="val">{int(summary.get('deny_count', 0))}</div></div>
    <div class="kpi"><div class="label">Ed25519 Verified</div><div class="val">{int(summary.get('verified_signatures', 0))}</div></div>
    <div class="kpi"><div class="label">Signature Failures</div><div class="val">{int(summary.get('failed_signatures', 0))}</div></div>
  </div>
  <table>
    <thead>
      <tr>
        <th>Trit / Verdict</th>
        <th>Signature</th>
        <th>Tx ID</th>
        <th>Agent</th>
        <th>Code &amp; Quarantine</th>
        <th>CanonFS Ref</th>
        <th>Policy SHA3-512</th>
        <th>Parent Receipt</th>
      </tr>
    </thead>
    <tbody>
      {rows_joined}
    </tbody>
  </table>
</body>
</html>
"""


def _format_text_summary(report: dict[str, Any]) -> str:
    if not report.get("ok") and "receipts" not in report:
        return f"ERROR: {report.get('error', 'inspection failed')}"
    summary = report.get("summary", {})
    lines = [
        f"T81 Receipt & Airlock Inspector ({report.get('mode', 'ledger')})",
        f"  Status:     {'ALL VERIFIED' if report.get('ok') else 'VERIFICATION FAILED'}",
        f"  Receipts:   {summary.get('total_receipts', 0)} "
        f"(+1 Allow: {summary.get('allow_count', 0)}, "
        f"0 Defer: {summary.get('defer_count', 0)}, "
        f"-1 Deny: {summary.get('deny_count', 0)})",
        f"  Signatures: {summary.get('verified_signatures', 0)} verified, "
        f"{summary.get('failed_signatures', 0)} failed",
        f"  Quarantine: {summary.get('quarantine_count', 0)} frozen manifest(s) "
        f"(pending: {summary.get('pending_quarantines', 0)}, "
        f"approved: {summary.get('approved_quarantines', 0)}, "
        f"rejected: {summary.get('rejected_quarantines', 0)})",
    ]
    for rec in report.get("receipts", []):
        trit = rec.get("trit", -1)
        trit_str = "+1" if trit == 1 else (" 0" if trit == 0 else "-1")
        sig_str = "OK" if rec.get("ed25519_verified") else "FAIL"
        qref = rec.get("quarantine_canonfs_ref") or ""
        qnote = f" quarantine={_short_hex(qref)}" if qref else ""
        lines.append(
            f"  [{trit_str} {rec.get('verdict', '?'):5s} | sig={sig_str}] "
            f"tx={rec.get('tx_id', '-')} agent={rec.get('agent_id', '-')} "
            f"code={rec.get('code', 'OK')} ref={_short_hex(rec.get('receipt_canonfs_ref'))}{qnote}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="t81-inspect",
        description="Local-first T81 Receipt & Airlock Inspector (offline Ed25519 + CanonFS).",
    )
    parser.add_argument("--ledger", default=".t81_receipt_ledger", help="Path to CanonFS receipt ledger")
    parser.add_argument("--bundle", default=None, help="Path to exported RFC-00D4 forensic bundle dir")
    parser.add_argument("--receipt", default=None, help="Filter by 64-hex receipt CanonFS ref")
    parser.add_argument("--quarantine", default=None, help="Inspect specific 64-hex quarantine manifest")
    parser.add_argument("--dump-out", default=None, help="Dump quarantined files into review directory")
    parser.add_argument("--html", default=None, help="Write self-contained offline HTML report")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON output")
    parser.add_argument("--cli", default=None, help="Override path to native `t81` binary")
    ns = parser.parse_args(argv)

    if ns.bundle:
        report = inspect_bundle(ns.bundle, cli_bin=ns.cli)
    else:
        report = inspect_ledger(
            ns.ledger,
            receipt_ref=ns.receipt,
            quarantine_ref=ns.quarantine,
            dump_out=ns.dump_out,
            cli_bin=ns.cli,
        )

    if ns.html:
        html_path = Path(ns.html)
        html_path.parent.mkdir(parents=True, exist_ok=True)
        html_path.write_text(render_html_report(report), encoding="utf-8")

    if ns.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(_format_text_summary(report))
        if ns.html:
            print(f"  HTML report written to: {ns.html}")

    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
