"""RFC-00D4 cryptographic agility envelope and {-1, 0, +1} PQC epoch policy.

Provides algorithm-agile signature envelopes (``t81.sig-envelope.v1``) and
Axion-aligned ternary policy evaluation for migrating T81 receipt bundles from
classical-only ``Ed25519`` to hybrid NIST post-quantum signatures:

- Classical: ``ed25519`` (RFC 8032)
- NIST FIPS 204 (lattice PQC): ``ml-dsa-65``, ``ml-dsa-87``
- NIST FIPS 205 (hash-based PQC, SHA3/SHAKE256): ``slh-dsa-shake-256f``,
  ``slh-dsa-shake-256s``

Scope boundary: this module evaluates signature metadata and externally
computed cryptographic verification results (e.g., from ``src/crypto/ed25519_bundle.cpp``,
OpenSSL 3.5+, or a NIST KAT-verified FIPS 204/205 backend). It does **not**
implement custom or pure-Python cryptographic primitives.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Any, Mapping, Sequence

SCHEMA_SIG_ENVELOPE_V1 = "t81.sig-envelope.v1"

APPROVED_HASH_ALGS: frozenset[str] = frozenset(("sha3-512",))

CLASSICAL_SIG_ALGS: frozenset[str] = frozenset(("ed25519",))
LATTICE_PQC_SIG_ALGS: frozenset[str] = frozenset(("ml-dsa-65", "ml-dsa-87"))
HASH_PQC_SIG_ALGS: frozenset[str] = frozenset(
    ("slh-dsa-shake-256f", "slh-dsa-shake-256s")
)
PQC_SIG_ALGS: frozenset[str] = LATTICE_PQC_SIG_ALGS | HASH_PQC_SIG_ALGS
APPROVED_SIG_ALGS: frozenset[str] = CLASSICAL_SIG_ALGS | PQC_SIG_ALGS

POLICY_MODES: tuple[str, ...] = (
    "permissive-classical",
    "quarantine-classical",
    "require-hybrid-pqc",
    "require-hash-based-pqc",
)


def _canonical_json(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _sha3_512_prefixed(text: str) -> str:
    return "sha3-512:" + hashlib.sha3_512(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class SignatureEntry:
    """Single detached signature record inside a crypto-agile envelope."""

    alg: str
    key_id: str
    sig_b64: str
    verified: bool

    def __post_init__(self) -> None:
        if not isinstance(self.alg, str) or not self.alg.strip():
            raise ValueError("alg must be a non-empty string")
        if not isinstance(self.key_id, str) or not self.key_id.strip():
            raise ValueError("key_id must be a non-empty string")
        if not isinstance(self.sig_b64, str) or not self.sig_b64.strip():
            raise ValueError("sig_b64 must be a non-empty string")
        if not isinstance(self.verified, bool):
            raise ValueError("verified must be a bool")

    def to_dict(self) -> dict[str, Any]:
        return {
            "alg": self.alg,
            "key_id": self.key_id,
            "sig_b64": self.sig_b64,
            "verified": self.verified,
        }


@dataclass(frozen=True)
class SignatureEnvelope:
    """Algorithm-agile RFC-00D4 signature envelope."""

    payload_sha3_512: str
    signatures: tuple[SignatureEntry, ...]
    hash_alg: str = "sha3-512"
    schema: str = SCHEMA_SIG_ENVELOPE_V1

    def __post_init__(self) -> None:
        if self.schema != SCHEMA_SIG_ENVELOPE_V1:
            raise ValueError(f"unsupported envelope schema: {self.schema!r}")
        if self.hash_alg not in APPROVED_HASH_ALGS:
            raise ValueError(
                f"unapproved hash_alg {self.hash_alg!r}; expected one of {sorted(APPROVED_HASH_ALGS)}"
            )
        if not isinstance(self.payload_sha3_512, str) or not self.payload_sha3_512.startswith(
            "sha3-512:"
        ):
            raise ValueError("payload_sha3_512 must start with 'sha3-512:'")

    @classmethod
    def from_legacy_ed25519(
        cls,
        *,
        payload_sha3_512: str,
        key_id: str,
        sig_b64: str,
        ed25519_verified: bool,
    ) -> "SignatureEnvelope":
        """Wrap an existing RFC-00D4 v1 Ed25519 receipt in a v1 agile envelope."""
        return cls(
            payload_sha3_512=payload_sha3_512,
            signatures=(
                SignatureEntry(
                    alg="ed25519",
                    key_id=key_id,
                    sig_b64=sig_b64,
                    verified=ed25519_verified,
                ),
            ),
        )

    def to_dict(self) -> dict[str, Any]:
        body: dict[str, Any] = {
            "schema": self.schema,
            "hash_alg": self.hash_alg,
            "payload_sha3_512": self.payload_sha3_512,
            "signatures": [s.to_dict() for s in self.signatures],
        }
        body["envelope_sha3_512"] = _sha3_512_prefixed(_canonical_json(body))
        return body


@dataclass(frozen=True)
class CryptoPolicyVerdict:
    """Ternary {-1, 0, +1} verdict from Axion crypto-epoch policy evaluation."""

    verdict_trit: int
    verdict: str
    policy_mode: str
    reason: str
    verified_algs: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "verdict_trit": self.verdict_trit,
            "verdict": self.verdict,
            "policy_mode": self.policy_mode,
            "reason": self.reason,
            "verified_algs": list(self.verified_algs),
        }


class CryptoEpochPolicy:
    """Fail-closed {-1, 0, +1} policy gate for classical-to-PQC receipt migration.

    Modes:
    - ``permissive-classical``: any verified approved signature (+1).
    - ``quarantine-classical``: verified hybrid PQC -> +1; verified classical-only
      -> 0 (quarantine for operator/human review); unverified/unapproved -> -1.
    - ``require-hybrid-pqc``: requires BOTH a verified classical signature
      (``ed25519``) AND a verified NIST PQC signature (FIPS 204 or FIPS 205) -> +1;
      otherwise -> -1.
    - ``require-hash-based-pqc``: requires a verified NIST FIPS 205 hash-based
      PQC signature (``slh-dsa-shake-256f``/``256s``) -> +1; otherwise -> -1.
    """

    def __init__(self, mode: str = "quarantine-classical") -> None:
        if mode not in POLICY_MODES:
            raise ValueError(f"unsupported policy mode {mode!r}; expected one of {POLICY_MODES!r}")
        self.mode = mode

    def evaluate(self, envelope: SignatureEnvelope) -> CryptoPolicyVerdict:
        if not envelope.signatures:
            return CryptoPolicyVerdict(
                verdict_trit=-1,
                verdict="deny",
                policy_mode=self.mode,
                reason="missing_signatures",
                verified_algs=(),
            )

        # Fail closed if any signature uses an unapproved algorithm or fails verification.
        for entry in envelope.signatures:
            if entry.alg not in APPROVED_SIG_ALGS:
                return CryptoPolicyVerdict(
                    verdict_trit=-1,
                    verdict="deny",
                    policy_mode=self.mode,
                    reason=f"unapproved_signature_algorithm:{entry.alg}",
                    verified_algs=(),
                )
            if not entry.verified:
                return CryptoPolicyVerdict(
                    verdict_trit=-1,
                    verdict="deny",
                    policy_mode=self.mode,
                    reason=f"signature_verification_failed:{entry.alg}",
                    verified_algs=(),
                )

        algs = tuple(sorted({entry.alg for entry in envelope.signatures}))
        alg_set = set(algs)
        has_classical = bool(alg_set & CLASSICAL_SIG_ALGS)
        has_pqc = bool(alg_set & PQC_SIG_ALGS)
        has_hash_pqc = bool(alg_set & HASH_PQC_SIG_ALGS)

        if self.mode == "permissive-classical":
            return CryptoPolicyVerdict(
                verdict_trit=1,
                verdict="allow",
                policy_mode=self.mode,
                reason="verified_approved_signature",
                verified_algs=algs,
            )

        if self.mode == "quarantine-classical":
            if has_pqc:
                return CryptoPolicyVerdict(
                    verdict_trit=1,
                    verdict="allow",
                    policy_mode=self.mode,
                    reason="verified_pqc_signature",
                    verified_algs=algs,
                )
            return CryptoPolicyVerdict(
                verdict_trit=0,
                verdict="quarantine",
                policy_mode=self.mode,
                reason="classical_only_signature_quarantined",
                verified_algs=algs,
            )

        if self.mode == "require-hybrid-pqc":
            if has_classical and has_pqc:
                return CryptoPolicyVerdict(
                    verdict_trit=1,
                    verdict="allow",
                    policy_mode=self.mode,
                    reason="verified_hybrid_classical_and_pqc",
                    verified_algs=algs,
                )
            return CryptoPolicyVerdict(
                verdict_trit=-1,
                verdict="deny",
                policy_mode=self.mode,
                reason="missing_hybrid_classical_and_pqc_pair",
                verified_algs=algs,
            )

        # require-hash-based-pqc
        if has_hash_pqc:
            return CryptoPolicyVerdict(
                verdict_trit=1,
                verdict="allow",
                policy_mode=self.mode,
                reason="verified_fips205_hash_based_pqc",
                verified_algs=algs,
            )
        return CryptoPolicyVerdict(
            verdict_trit=-1,
            verdict="deny",
            policy_mode=self.mode,
            reason="missing_fips205_hash_based_pqc",
            verified_algs=algs,
        )
