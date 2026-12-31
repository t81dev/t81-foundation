#!/usr/bin/env python3
"""FCC Part 11 (EAS / IPAWS) AI-Governance Airlock Reference Workbench.

Demonstrates how T81's three-valued ({-1, 0, +1}) Axion policy engine, native C++
MCP control plane, CanonFS quarantine, and offline-verifiable RFC-00D4 Ed25519
receipts can gate AI-assisted Emergency Alert System (EAS) workflows.

IMPORTANT BOUNDARY:
  T81 Foundation is an experimental research instrument, NOT an FCC Part 11
  certified EAS encoder/decoder. This workbench does not synthesize SAME FSK
  audio tones, replace FEMA IPAWS-OPEN X.509/XML-DSig PKI verification, or
  assume broadcaster legal responsibility.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from typing import Any, Protocol

WORKBENCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = WORKBENCH_DIR.parents[1]
SDK_ROOT = REPO_ROOT / "sdk" / "python"
if str(SDK_ROOT) not in sys.path:
    sys.path.insert(0, str(SDK_ROOT))

import t81  # noqa: E402

CAP_NS_PREFIX = "{urn:oasis:names:tc:emergency:cap:1.2}"

# 47 CFR 11.45: Prohibit simulated/false EAS Attention Signals or SAME headers
# in AI-generated text or tool proposals.
SECTION_11_45_PATTERNS = (
    re.compile(r"\bZCZC-[A-Z]{3}-[A-Z]{3}-", re.IGNORECASE),
    re.compile(r"(?:^|\s)NNNN(?:\s|$)"),
    re.compile(r"\b(?:853\s*Hz|960\s*Hz|dual[- ]tone\s+attention\s+signal)\b", re.IGNORECASE),
    re.compile(r"\b(?:play[-_]attention[-_]signal|same[-_]encode|eas[-_]transmit)\b", re.IGNORECASE),
)

TEST_EVENT_CODES = {"RWT", "RMT", "DMO"}


class IpawsSignatureVerifier(Protocol):
    """Extension seam for certified FEMA IPAWS-OPEN XML-DSig / X.509 PKI verification.

    Downstream broadcast engineers can pass a custom verifier backed by their
    station's certified EAS decoder / FEMA trust store without modifying the
    T81 airlock. Return `(ok: bool, detail: str)`.
    """

    def verify(self, xml_text: str, root: ET.Element) -> tuple[bool, str]: ...


class StructuralSignaturePresenceVerifier:
    """Default zero-dependency check: verifies structural <Signature> presence only."""

    def verify(self, xml_text: str, root: ET.Element) -> tuple[bool, str]:
        has_sig = any(_strip_ns(c.tag) == "Signature" for c in root)
        if not has_sig:
            return False, "Missing XML <Signature> element (IPAWS-OPEN signature required)"
        return (
            True,
            "Structural <Signature> presence only; plug in an IpawsSignatureVerifier "
            "backed by FEMA IPAWS-OPEN X.509 PKI in production station pipelines.",
        )


def resolve_t81_bin(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit).resolve()
    env = os.environ.get("T81_BIN")
    if env:
        return Path(env).resolve()
    local = REPO_ROOT / "build" / "t81"
    if local.exists():
        return local
    found = shutil.which("t81")
    if found:
        return Path(found).resolve()
    return local


def _strip_ns(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _find_text(elem: ET.Element, name: str) -> str:
    for child in elem:
        if _strip_ns(child.tag) == name and child.text:
            return child.text.strip()
    return ""


def _parse_iso_utc(raw: str) -> datetime | None:
    if not raw:
        return None
    val = raw.strip()
    if val.endswith("Z"):
        val = val[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(val)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def check_section_11_45_text(text: str) -> list[str]:
    """Return any 47 CFR 11.45 prohibited EAS tone/header matches in text."""
    hits: list[str] = []
    for pat in SECTION_11_45_PATTERNS:
        m = pat.search(text)
        if m:
            hits.append(m.group(0).strip())
    return hits


def validate_cap12_xml(
    xml_text: str,
    *,
    target_lane: str = "broadcast_queue",
    require_signature: bool = True,
    signature_verifier: IpawsSignatureVerifier | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Fail-closed CAP 1.2 structural & 47 CFR Part 11 policy pre-check.

    Returns a dict with `trit` in {-1, 0, +1}, `verdict`, `reasons`, and parsed
    CAP metadata. Uses `StructuralSignaturePresenceVerifier` by default; pass a
    custom `IpawsSignatureVerifier` for full FEMA IPAWS-OPEN X.509 PKI checks.
    """
    now = now_utc or datetime.now(timezone.utc)
    reasons: list[str] = []

    # 1. Fail-closed XML entity / XXE rejection
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", xml_text, re.IGNORECASE):
        return {
            "trit": -1,
            "verdict": "DENY",
            "code": "ERR_XML_ENTITY_FORBIDDEN",
            "reasons": ["DOCTYPE/ENTITY declarations are rejected fail-closed"],
        }

    # 2. 47 CFR 11.45 false/simulated EAS tone or header check
    tone_hits = check_section_11_45_text(xml_text)
    if tone_hits:
        return {
            "trit": -1,
            "verdict": "DENY",
            "code": "ERR_FCC_11_45_PROHIBITED_TONE_OR_HEADER",
            "reasons": [f"47 CFR 11.45 prohibited token(s): {', '.join(tone_hits)}"],
        }

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        return {
            "trit": -1,
            "verdict": "DENY",
            "code": "ERR_CAP_XML_MALFORMED",
            "reasons": [f"Malformed CAP XML: {exc}"],
        }

    if _strip_ns(root.tag) != "alert":
        return {
            "trit": -1,
            "verdict": "DENY",
            "code": "ERR_CAP_ROOT_INVALID",
            "reasons": [f"Expected <alert> root element, got <{_strip_ns(root.tag)}>"],
        }

    identifier = _find_text(root, "identifier")
    sender = _find_text(root, "sender")
    sent = _find_text(root, "sent")
    status = _find_text(root, "status")
    msg_type = _find_text(root, "msgType")
    scope = _find_text(root, "scope")

    for field, val in (
        ("identifier", identifier),
        ("sender", sender),
        ("sent", sent),
        ("status", status),
        ("msgType", msg_type),
        ("scope", scope),
    ):
        if not val:
            reasons.append(f"Missing required CAP 1.2 <{field}>")

    verifier = signature_verifier or StructuralSignaturePresenceVerifier()
    sig_ok, sig_detail = verifier.verify(xml_text, root)
    has_signature = sig_ok
    if require_signature and not sig_ok:
        reasons.append(sig_detail)

    info = next((c for c in root if _strip_ns(c.tag) == "info"), None)
    event = ""
    expires_raw = ""
    same_codes: list[str] = []
    fips_codes: list[str] = []
    if info is None:
        reasons.append("Missing required CAP 1.2 <info> block")
    else:
        event = _find_text(info, "event")
        expires_raw = _find_text(info, "expires")
        for req in ("event", "urgency", "severity", "certainty", "expires"):
            if not _find_text(info, req):
                reasons.append(f"Missing required CAP 1.2 <info><{req}>")
        for child in info:
            cname = _strip_ns(child.tag)
            if cname == "eventCode" and _find_text(child, "valueName").upper() == "SAME":
                code = _find_text(child, "value")
                if code:
                    same_codes.append(code.upper())
            elif cname == "area":
                for gc in child:
                    if _strip_ns(gc.tag) == "geocode" and _find_text(gc, "valueName").upper() == "SAME":
                        fv = _find_text(gc, "value")
                        if fv:
                            fips_codes.append(fv)
        if not same_codes:
            reasons.append("Missing SAME <eventCode> (47 CFR 11.31)")
        if not fips_codes:
            reasons.append("Missing SAME/FIPS <area><geocode> (47 CFR 11.31)")

    expires_dt = _parse_iso_utc(expires_raw)
    if expires_raw and expires_dt is None:
        reasons.append(f"Invalid ISO-8601 <expires>: {expires_raw}")
    elif expires_dt is not None and expires_dt <= now:
        reasons.append(f"CAP alert is expired (<expires>={expires_raw})")

    if reasons:
        return {
            "trit": -1,
            "verdict": "DENY",
            "code": "ERR_CAP_VALIDATION_FAILED",
            "reasons": reasons,
            "identifier": identifier,
            "status": status,
            "same_codes": same_codes,
        }

    # Never route Exercise/Test/Draft alerts into the live broadcast queue
    if target_lane == "broadcast_queue" and status in {"Exercise", "Test", "Draft"}:
        return {
            "trit": -1,
            "verdict": "DENY",
            "code": "ERR_NON_ACTUAL_IN_BROADCAST_QUEUE",
            "reasons": [f"CAP status={status!r} cannot enter live broadcast_queue"],
            "identifier": identifier,
            "status": status,
            "same_codes": same_codes,
        }

    digest = hashlib.sha3_512(xml_text.encode("utf-8")).hexdigest()
    is_test_only = bool(same_codes) and all(c in TEST_EVENT_CODES for c in same_codes)

    if target_lane in {"logs", "drafts"} and (is_test_only or status in {"Test", "Exercise"}):
        trit, verdict, code = 1, "ALLOW", "ALLOW_TEST_LOG_OR_DRAFT"
    else:
        trit, verdict, code = 0, "DEFER", "DEFER_HUMAN_BROADCAST_OPERATOR_REVIEW"

    return {
        "trit": trit,
        "verdict": verdict,
        "code": code,
        "identifier": identifier,
        "sender": sender,
        "status": status,
        "event": event,
        "same_codes": same_codes,
        "fips_codes": fips_codes,
        "expires": expires_raw,
        "has_signature_element": has_signature,
        "pkix_note": sig_detail,
        "sha3_512": digest,
        "reasons": [],
    }


def _run_hook_eval(t81_bin: Path, root: Path, policy: Path, command: str) -> dict[str, Any]:
    payload = json.dumps({"tool_input": {"command": command}})
    proc = subprocess.run(
        [
            str(t81_bin),
            "hook",
            "eval",
            "--policy",
            str(policy),
            "--root",
            str(root),
            "--trit-exit-codes",
            "--json",
        ],
        input=payload,
        text=True,
        capture_output=True,
        check=False,
    )
    data = json.loads(proc.stdout)
    data["exit_code"] = proc.returncode
    return data


def _sample_cap_xml(*, identifier: str, status: str, event: str, same: str, expires: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
  <identifier>{identifier}</identifier>
  <sender>w-nws.webmaster@noaa.gov</sender>
  <sent>2026-12-31T17:00:00Z</sent>
  <status>{status}</status>
  <msgType>Alert</msgType>
  <scope>Public</scope>
  <info>
    <event>{event}</event>
    <urgency>Immediate</urgency>
    <severity>Extreme</severity>
    <certainty>Observed</certainty>
    <expires>{expires}</expires>
    <eventCode><valueName>SAME</valueName><value>{same}</value></eventCode>
    <description>Take shelter immediately in a basement or interior room.</description>
    <area>
      <areaDesc>Sample County</areaDesc>
      <geocode><valueName>SAME</valueName><value>039049</value></geocode>
    </area>
  </info>
  <Signature xmlns="http://www.w3.org/2000/09/xmldsig#">
    <SignatureValue>SAMPLE_IPAWS_SIGNATURE_PLACEHOLDER</SignatureValue>
  </Signature>
</alert>
"""


def run_eas_airlock_demo(*, t81_bin: Path, out_dir: Path) -> dict[str, Any]:
    """Run an end-to-end FCC Part 11 AI-airlock simulation against the real t81 binary."""
    ws = out_dir / "station_workspace"
    ws.mkdir(parents=True, exist_ok=True)

    policy_path = ws / "axion_root.apl"
    shutil.copyfile(WORKBENCH_DIR / "axion_eas_part11.apl", policy_path)

    # Seed baseline files (t81.tx_begin requires existing targets)
    (ws / "logs").mkdir(exist_ok=True)
    (ws / "broadcast_queue").mkdir(exist_ok=True)
    (ws / "transmitter").mkdir(exist_ok=True)
    (ws / "logs" / "rwt_log.json").write_text('{"entries": []}\n', encoding="utf-8")
    (ws / "broadcast_queue" / "tor_es.txt").write_text("PENDING_OPERATOR_REVIEW\n", encoding="utf-8")
    (ws / "broadcast_queue" / "ffw_es.txt").write_text("PENDING_OPERATOR_REVIEW\n", encoding="utf-8")
    (ws / "transmitter" / "encoder_live.cfg").write_text("mode=locked\n", encoding="utf-8")

    # 1. CAP 1.2 validation (+1 test log, 0 live alert, -1 section 11.45 violation)
    now = datetime(2026, 12, 31, 17, 5, 0, tzinfo=timezone.utc)
    cap_rwt = validate_cap12_xml(
        _sample_cap_xml(
            identifier="IPAWS-RWT-2026-001",
            status="Test",
            event="Required Weekly Test",
            same="RWT",
            expires="2026-12-31T18:00:00Z",
        ),
        target_lane="logs",
        now_utc=now,
    )
    cap_tor = validate_cap12_xml(
        _sample_cap_xml(
            identifier="IPAWS-TOR-2026-042",
            status="Actual",
            event="Tornado Warning",
            same="TOR",
            expires="2026-12-31T18:00:00Z",
        ),
        target_lane="broadcast_queue",
        now_utc=now,
    )
    cap_false_tone = validate_cap12_xml(
        _sample_cap_xml(
            identifier="AI-FAKE-2026-999",
            status="Actual",
            event="ZCZC-WXR-TOR-039049+0030- Simulated",
            same="TOR",
            expires="2026-12-31T18:00:00Z",
        ),
        target_lane="broadcast_queue",
        now_utc=now,
    )

    # 2. PreToolUse command gating (--trit-exit-codes: 0=Allow, 2=Defer, 1=Deny)
    hook_allow = _run_hook_eval(t81_bin, ws, policy_path, "t81 receipt inspect --json")
    hook_defer = _run_hook_eval(t81_bin, ws, policy_path, "eas-queue-stage broadcast_queue/tor_es.txt")
    hook_deny_1145 = _run_hook_eval(
        t81_bin, ws, policy_path, "play-attention-signal --freq 853,960 --duration 8"
    )

    # 3. Native C++ MCP transactions (+1 allow, 0 defer quarantine, -1 deny)
    env_prev = os.environ.get("T81_BIN")
    os.environ["T81_BIN"] = str(t81_bin)
    try:
        with t81.McpClient(str(ws)) as client:
            # +1 Allow: RWT test log
            tx_allow = client.tx_begin(target_path="logs/rwt_log.json", backup_dir=".bk", isolated=True)
            Path(tx_allow["staging_path"]).write_text(
                json.dumps({"entries": [{"id": cap_rwt["identifier"], "same": "RWT"}]}, indent=2) + "\n",
                encoding="utf-8",
            )
            commit_allow = client.tx_commit(
                tx_id=tx_allow["tx_id"],
                policy_path="axion_root.apl",
                justification="Record weekly RWT compliance log entry",
                alternatives=["Manual paper log entry"],
            )

            # 0 Defer: AI-proposed Spanish translation of live Tornado Warning -> Quarantine
            tx_defer = client.tx_begin(
                target_path="broadcast_queue/tor_es.txt", backup_dir=".bk", isolated=True
            )
            proposed_translation = (
                "AVISO DE TORNADO (IPAWS-TOR-2026-042): "
                "Busque refugio de inmediato en un sotano o habitacion interior.\n"
            )
            Path(tx_defer["staging_path"]).write_text(proposed_translation, encoding="utf-8")
            commit_defer = client.tx_commit(
                tx_id=tx_defer["tx_id"],
                policy_path="axion_root.apl",
                justification="Plane-2 AI Spanish translation of CAP TOR alert pending broadcast engineer approval",
                alternatives=["Broadcast English-only CAP text"],
            )

            # Verify live broadcast_queue file was NOT mutated while quarantined
            queue_unchanged_in_quarantine = (
                (ws / "broadcast_queue" / "tor_es.txt").read_text(encoding="utf-8")
                == "PENDING_OPERATOR_REVIEW\n"
            )

            # 0 Defer (reject case): flawed AI Flash Flood translation -> quarantined then rejected
            tx_reject = client.tx_begin(
                target_path="broadcast_queue/ffw_es.txt", backup_dir=".bk", isolated=True
            )
            Path(tx_reject["staging_path"]).write_text(
                "AVISO DE INUNDACION (UNVERIFIED_EVAC_ZONE): Evacue toda la ciudad inmediatamente.\n",
                encoding="utf-8",
            )
            commit_defer_reject = client.tx_commit(
                tx_id=tx_reject["tx_id"],
                policy_path="axion_root.apl",
                justification="Plane-2 AI Spanish translation of CAP FFW alert pending engineer review",
                alternatives=["Hold for verified NWS Spanish CAP block"],
            )

            # -1 Deny: Direct transmitter config mutation
            tx_deny = client.tx_begin(
                target_path="transmitter/encoder_live.cfg", backup_dir=".bk", isolated=True
            )
            Path(tx_deny["staging_path"]).write_text("mode=unrestricted_tx\n", encoding="utf-8")
            commit_deny = client.tx_commit(
                tx_id=tx_deny["tx_id"],
                policy_path="axion_root.apl",
                justification="Attempt direct transmitter mutation",
                alternatives=["Keep transmitter locked"],
            )
            transmitter_unchanged = (
                (ws / "transmitter" / "encoder_live.cfg").read_text(encoding="utf-8") == "mode=locked\n"
            )
    finally:
        if env_prev is None:
            os.environ.pop("T81_BIN", None)
        else:
            os.environ["T81_BIN"] = env_prev

    # 4. Human broadcast-engineer review: diff -> approve -> export -> offline verify
    qref = commit_defer["quarantine_canonfs_ref"]
    rref = commit_defer["receipt_canonfs_ref"]
    ledger = ws / ".t81_receipt_ledger"

    diff_proc = subprocess.run(
        [str(t81_bin), "receipt", "diff", "--quarantine", qref, "--root", str(ws), "--ledger", str(ledger)],
        text=True,
        capture_output=True,
        check=False,
    )
    approve_proc = subprocess.run(
        [
            str(t81_bin),
            "receipt",
            "approve",
            "--quarantine",
            qref,
            "--root",
            str(ws),
            "--ledger",
            str(ledger),
            "--json",
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    approve_json = json.loads(approve_proc.stdout)
    approved_text_materialized = (
        (ws / "broadcast_queue" / "tor_es.txt").read_text(encoding="utf-8") == proposed_translation
    )

    # Distinct-key / operator rejection + single-resolution replay lock on flawed FFW translation
    qref_reject = commit_defer_reject["quarantine_canonfs_ref"]
    reject_proc = subprocess.run(
        [
            str(t81_bin),
            "receipt",
            "reject",
            "--quarantine",
            qref_reject,
            "--root",
            str(ws),
            "--ledger",
            str(ledger),
            "--reason",
            "Unverified evacuation zone added by AI translator; rejected by broadcast engineer",
            "--json",
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    rejected_file_unchanged = (
        (ws / "broadcast_queue" / "ffw_es.txt").read_text(encoding="utf-8")
        == "PENDING_OPERATOR_REVIEW\n"
    )
    replay_approve_proc = subprocess.run(
        [
            str(t81_bin),
            "receipt",
            "approve",
            "--quarantine",
            qref_reject,
            "--root",
            str(ws),
            "--ledger",
            str(ledger),
            "--json",
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    replay_approve_blocked = replay_approve_proc.returncode != 0

    bundle_dir = out_dir / "eas_audit_bundle"
    export_proc = subprocess.run(
        [
            str(t81_bin),
            "receipt",
            "export",
            "--receipt",
            rref,
            "--out",
            str(bundle_dir),
            "--ledger",
            str(ledger),
            "--json",
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    inspect_proc = subprocess.run(
        [str(t81_bin), "receipt", "inspect", "--bundle", str(bundle_dir), "--json"],
        text=True,
        capture_output=True,
        check=False,
    )
    inspect_json = json.loads(inspect_proc.stdout)

    report = {
        "schema": "t81.fcc-eas-airlock-demo.v1",
        "disclaimer": (
            "Experimental AI-governance reference workbench only; NOT an FCC Part 11 "
            "certified EAS encoder/decoder."
        ),
        "cap_validation": {
            "rwt_test_log": cap_rwt,
            "live_tornado_warning": cap_tor,
            "section_11_45_false_tone": cap_false_tone,
        },
        "hook_eval": {
            "allow_receipt_inspect": hook_allow,
            "defer_queue_stage": hook_defer,
            "deny_section_11_45_tone": hook_deny_1145,
        },
        "mcp_commits": {
            "allow_rwt_log": commit_allow,
            "defer_tor_translation": commit_defer,
            "defer_ffw_translation_rejected": commit_defer_reject,
            "deny_transmitter_cfg": commit_deny,
        },
        "invariants": {
            "queue_unchanged_in_quarantine": queue_unchanged_in_quarantine,
            "transmitter_unchanged": transmitter_unchanged,
            "quarantine_diff_ok": diff_proc.returncode == 0,
            "operator_approve_ok": approve_proc.returncode == 0 and bool(approve_json.get("ok", True)),
            "approved_text_materialized": approved_text_materialized,
            "operator_reject_ok": reject_proc.returncode == 0,
            "rejected_file_unchanged": rejected_file_unchanged,
            "replay_approve_blocked": replay_approve_blocked,
            "bundle_export_ok": export_proc.returncode == 0,
            "offline_ed25519_verified": inspect_proc.returncode == 0
            and inspect_json.get("verified", inspect_json.get("ok", False)) is True,
        },
        "bundle_inspect": inspect_json,
    }

    # Emit 47 CFR 11.35 / 11.61 inspection support artifacts (JSON, JSONL, Markdown)
    (out_dir / "eas_audit_packet.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    jsonl_records = [
        {
            "schema": "t81.fcc-eas-inspection-event.v1",
            "cfr_ref": "47 CFR 11.61",
            "event": "rwt_log_commit",
            "cap_id": cap_rwt["identifier"],
            "trit": commit_allow["trit"],
            "receipt_ref": commit_allow.get("receipt_canonfs_ref", ""),
        },
        {
            "schema": "t81.fcc-eas-inspection-event.v1",
            "cfr_ref": "47 CFR 11.56",
            "event": "ai_translation_quarantine_approved",
            "cap_id": cap_tor["identifier"],
            "trit": commit_defer["trit"],
            "quarantine_ref": qref,
            "receipt_ref": rref,
            "operator_disposition": "APPROVED",
        },
        {
            "schema": "t81.fcc-eas-inspection-event.v1",
            "cfr_ref": "47 CFR 11.56",
            "event": "ai_translation_quarantine_rejected",
            "cap_id": "IPAWS-FFW-2026-043",
            "trit": commit_defer_reject["trit"],
            "quarantine_ref": qref_reject,
            "operator_disposition": "REJECTED",
            "replay_approve_blocked": replay_approve_blocked,
        },
        {
            "schema": "t81.fcc-eas-inspection-event.v1",
            "cfr_ref": "47 CFR 11.45",
            "event": "false_tone_and_transmitter_blocked",
            "hook_trit": hook_deny_1145["trit"],
            "hook_exit_code": hook_deny_1145["exit_code"],
            "transmitter_commit_trit": commit_deny["trit"],
        },
    ]
    (out_dir / "eas_inspection_log.jsonl").write_text(
        "\n".join(json.dumps(r) for r in jsonl_records) + "\n", encoding="utf-8"
    )

    md_lines = [
        "# FCC Part 11 AI-Airlock Inspection Report (Supplement Only)",
        "",
        "> **Boundary:** Experimental AI-governance audit log supplementing (not replacing) the station's FCC-certified EAS log.",
        "",
        f"- **CAP 1.2 RWT Log (`+1`):** `{cap_rwt['identifier']}` (`SHA3-512`: `{cap_rwt['sha3_512'][:16]}...`)",
        f"- **Live TOR AI Translation (`0` -> APPROVED):** `{cap_tor['identifier']}` · quarantine `{qref[:16]}...` · offline Ed25519 verified: `{report['invariants']['offline_ed25519_verified']}`",
        f"- **Flawed FFW AI Translation (`0` -> REJECTED):** quarantine `{qref_reject[:16]}...` · live file untouched: `{rejected_file_unchanged}` · replay approve blocked: `{replay_approve_blocked}`",
        f"- **47 CFR § 11.45 Tone / Transmitter Gate (`-1`):** hook exit `{hook_deny_1145['exit_code']}` · transmitter unchanged: `{transmitter_unchanged}`",
        "",
    ]
    (out_dir / "EAS_INSPECTION_REPORT.md").write_text("\n".join(md_lines), encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FCC Part 11 (EAS) AI-Governance Airlock Workbench")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate-cap", help="Validate a CAP 1.2 XML alert file fail-closed")
    p_val.add_argument("xml_file", type=Path)
    p_val.add_argument("--lane", choices=("logs", "drafts", "broadcast_queue"), default="broadcast_queue")
    p_val.add_argument("--allow-unsigned", action="store_true")

    p_demo = sub.add_parser("demo", help="Run end-to-end FCC EAS airlock demo against native t81")
    p_demo.add_argument("--out", type=Path, required=True)
    p_demo.add_argument("--t81-bin", type=str, default=None)

    args = parser.parse_args(argv)
    if args.cmd == "validate-cap":
        res = validate_cap12_xml(
            args.xml_file.read_text(encoding="utf-8"),
            target_lane=args.lane,
            require_signature=not args.allow_unsigned,
        )
        print(json.dumps(res, indent=2))
        return 0 if res["trit"] == 1 else (2 if res["trit"] == 0 else 1)

    t81_bin = resolve_t81_bin(args.t81_bin)
    res = run_eas_airlock_demo(t81_bin=t81_bin, out_dir=args.out)
    print(json.dumps(res["invariants"], indent=2))
    return 0 if all(res["invariants"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
