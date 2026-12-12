"""Offline-verifiable federated multi-agent handoff bundles (RFC-00D0 + RFC-00D4-PQC).

Combines T81's three substrate primitives into a single tamper-evident packet
(`t81.federated-handoff.v1`) that Agent A in Workspace 1 can hand to Agent B
in Workspace 2 with zero network calls or shared mutable state:
  1. Canonical `RFC-00D0` Base-81 `ServiceDescriptor` identity for source & target.
  2. Immutable `RFC-00D4` receipt references (and optional `RFC-00D9` grant ref).
  3. Cryptographic-agility `t81.sig-envelope.v1` signatures evaluated fail-closed
     under `Axion`'s `{-1, 0, +1}` `CryptoEpochPolicy` (`permissive-classical`,
     `quarantine-classical`, `require-hybrid-pqc`, `require-hash-based-pqc`).
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Any, Mapping, Sequence

from .base81_resolver import ServiceDescriptor
from .crypto_agility import (
    CryptoEpochPolicy,
    OpenSslKeyPair,
    OpenSslPqcBackend,
    SignatureEntry,
    SignatureEnvelope,
)

SCHEMA_FEDERATED_HANDOFF_V1 = "t81.federated-handoff.v1"


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _sha3_512_prefixed(text: str) -> str:
    return "sha3-512:" + hashlib.sha3_512(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class FederatedHandoffVerification:
    """Result of offline fail-closed verification of a federated handoff bundle."""

    ok: bool
    trit: int
    verdict: str
    code: str
    source_service_id: str
    target_service_id: str
    verified_algs: tuple[str, ...]
    handoff_sha3_512: str


def create_federated_handoff(
    *,
    source_descriptor: ServiceDescriptor,
    target_descriptor: ServiceDescriptor,
    receipt_refs: Sequence[str],
    keypairs: Sequence[OpenSslKeyPair],
    elevation_grant_ref: str = "",
    summary: str = "",
    backend: OpenSslPqcBackend | None = None,
) -> dict[str, Any]:
    """Seal a signed `t81.federated-handoff.v1` bundle for offline cross-workspace handoff."""
    if not receipt_refs:
        raise ValueError("federated handoff requires at least one RFC-00D4 receipt_ref")
    if not keypairs:
        raise ValueError("federated handoff requires at least one signing keypair")

    # Validate descriptors via canonical round-trip before sealing.
    src_verified = ServiceDescriptor.from_dict(source_descriptor.to_dict())
    dst_verified = ServiceDescriptor.from_dict(target_descriptor.to_dict())

    body = {
        "schema": SCHEMA_FEDERATED_HANDOFF_V1,
        "source_descriptor": src_verified.to_dict(),
        "target_descriptor": dst_verified.to_dict(),
        "receipt_refs": list(receipt_refs),
        "elevation_grant_ref": str(elevation_grant_ref),
        "summary": str(summary),
    }
    canonical_body_bytes = _canonical_json(body).encode("utf-8")
    pqc = backend or OpenSslPqcBackend()
    envelope = pqc.sign_hybrid_envelope(canonical_body_bytes, keypairs)

    bundle = {
        **body,
        "signature_envelope": envelope.to_dict(),
    }
    bundle["handoff_sha3_512"] = _sha3_512_prefixed(_canonical_json(bundle))
    return bundle


def verify_federated_handoff(
    bundle: Mapping[str, Any],
    *,
    public_keys: Mapping[str, str],
    policy_mode: str = "require-hybrid-pqc",
    backend: OpenSslPqcBackend | None = None,
) -> FederatedHandoffVerification:
    """Verify a `t81.federated-handoff.v1` bundle offline and fail-closed."""
    if bundle.get("schema") != SCHEMA_FEDERATED_HANDOFF_V1:
        return FederatedHandoffVerification(
            ok=False,
            trit=-1,
            verdict="deny",
            code="ERR_UNSUPPORTED_SCHEMA",
            source_service_id="",
            target_service_id="",
            verified_algs=(),
            handoff_sha3_512="",
        )

    # 1. Verify outer handoff_sha3_512 integrity digest
    claimed_digest = str(bundle.get("handoff_sha3_512", ""))
    unsigned_copy = {k: v for k, v in bundle.items() if k != "handoff_sha3_512"}
    computed_digest = _sha3_512_prefixed(_canonical_json(unsigned_copy))
    if not claimed_digest or claimed_digest != computed_digest:
        return FederatedHandoffVerification(
            ok=False,
            trit=-1,
            verdict="deny",
            code="ERR_HANDOFF_TAMPERED",
            source_service_id="",
            target_service_id="",
            verified_algs=(),
            handoff_sha3_512=computed_digest,
        )

    # 2. Verify both RFC-00D0 Base-81 service descriptors
    try:
        src_desc = ServiceDescriptor.from_dict(bundle["source_descriptor"])
        dst_desc = ServiceDescriptor.from_dict(bundle["target_descriptor"])
    except Exception:
        return FederatedHandoffVerification(
            ok=False,
            trit=-1,
            verdict="deny",
            code="ERR_INVALID_DESCRIPTOR",
            source_service_id="",
            target_service_id="",
            verified_algs=(),
            handoff_sha3_512=claimed_digest,
        )

    # 3. Reconstruct canonical signed body and re-verify every signature via OpenSSL
    body = {
        "schema": SCHEMA_FEDERATED_HANDOFF_V1,
        "source_descriptor": src_desc.to_dict(),
        "target_descriptor": dst_desc.to_dict(),
        "receipt_refs": list(bundle.get("receipt_refs") or []),
        "elevation_grant_ref": str(bundle.get("elevation_grant_ref", "")),
        "summary": str(bundle.get("summary", "")),
    }
    if not body["receipt_refs"]:
        return FederatedHandoffVerification(
            ok=False,
            trit=-1,
            verdict="deny",
            code="ERR_MISSING_RECEIPT_REFS",
            source_service_id=src_desc.service_id,
            target_service_id=dst_desc.service_id,
            verified_algs=(),
            handoff_sha3_512=claimed_digest,
        )

    raw_env = bundle.get("signature_envelope")
    if not isinstance(raw_env, Mapping):
        return FederatedHandoffVerification(
            ok=False,
            trit=-1,
            verdict="deny",
            code="ERR_MISSING_SIGNATURE_ENVELOPE",
            source_service_id=src_desc.service_id,
            target_service_id=dst_desc.service_id,
            verified_algs=(),
            handoff_sha3_512=claimed_digest,
        )

    try:
        entries = tuple(
            SignatureEntry(
                alg=str(s["alg"]),
                key_id=str(s["key_id"]),
                sig_b64=str(s["sig_b64"]),
                verified=False,  # Always re-verify cryptographically; never trust claimed flag.
            )
            for s in (raw_env.get("signatures") or [])
        )
        unverified_env = SignatureEnvelope(
            payload_sha3_512=str(raw_env.get("payload_sha3_512", "")),
            signatures=entries,
            hash_alg=str(raw_env.get("hash_alg", "sha3-512")),
        )
    except Exception:
        return FederatedHandoffVerification(
            ok=False,
            trit=-1,
            verdict="deny",
            code="ERR_MALFORMED_SIGNATURE_ENVELOPE",
            source_service_id=src_desc.service_id,
            target_service_id=dst_desc.service_id,
            verified_algs=(),
            handoff_sha3_512=claimed_digest,
        )

    pqc = backend or OpenSslPqcBackend()
    verified_env = pqc.verify_hybrid_envelope(
        _canonical_json(body).encode("utf-8"),
        unverified_env,
        public_keys,
    )
    policy_verdict = CryptoEpochPolicy(policy_mode).evaluate(verified_env)
    return FederatedHandoffVerification(
        ok=(policy_verdict.verdict_trit == 1),
        trit=policy_verdict.verdict_trit,
        verdict=policy_verdict.verdict,
        code="OK" if policy_verdict.verdict_trit == 1 else policy_verdict.reason,
        source_service_id=src_desc.service_id,
        target_service_id=dst_desc.service_id,
        verified_algs=policy_verdict.verified_algs,
        handoff_sha3_512=claimed_digest,
    )
