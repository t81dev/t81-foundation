# RFC-00D4-PQC: Cryptographic Agility & Hybrid Post-Quantum Migration Addendum

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [RFC-00D4-PQC: Cryptographic Agility & Hybrid Post-Quantum Migration Addendum](#rfc-00d4-pqc-cryptographic-agility-&-hybrid-post-quantum-migration-addendum)
  - [1. Motivation & Cryptographic Inventory](#1-motivation-&-cryptographic-inventory)
  - [2. Additive Signature Envelope (`t81.sig-envelope.v1`)](#2-additive-signature-envelope-`t81sig-envelopev1`)
    - [Approved Algorithm Registry (No Custom Cryptography)](#approved-algorithm-registry-no-custom-cryptography)
  - [3. PQC Backend Roadmap (`v2.5.0`, Non-Blocking for `v2.4.0`)](#3-pqc-backend-roadmap-`v250`-non-blocking-for-`v240`)
  - [4. `Axion` `{-1, 0, +1}` Crypto-Epoch Policy](#4-`axion`-`{-1-0-+1}`-crypto-epoch-policy)
  - [5. Non-Claims](#5-non-claims)

<!-- T81-TOC:END -->


**Status:** Draft proposal (additive to accepted `RFC-00D4`; does not modify `docs/governance/PUBLIC_API_LOCK.json` `v2.3.1` or break existing `Ed25519` v1 bundles).
**Date:** 2026-12-06

## 1. Motivation & Cryptographic Inventory

Following December 2026 NSA and NIST guidance accelerating transition to post-quantum cryptography (PQC), this addendum audits T81's current cryptographic surfaces and specifies a minimal, backward-compatible migration path:

- **`CanonFS` content addressing (`SHA3-512`):** Already post-quantum resilient (`256`-bit post-quantum preimage security under Grover). **No storage format migration is required.**
- **`RFC-00D4` detached receipt bundles (`src/crypto/ed25519_bundle.cpp`):** Currently hard-coded to classical `Ed25519` (`RFC 8032`). This creates single-algorithm lock-in against both quantum (Shor) and potential future classical/AI-assisted elliptic-curve weaknesses.

## 2. Additive Signature Envelope (`t81.sig-envelope.v1`)

Receipts gain an optional multi-signature envelope while keeping legacy `Ed25519`-only bundles readable via `SignatureEnvelope.from_legacy_ed25519(...)`:

```json
{
  "schema": "t81.sig-envelope.v1",
  "hash_alg": "sha3-512",
  "payload_sha3_512": "sha3-512:...",
  "signatures": [
    {"alg": "ed25519", "key_id": "...", "sig_b64": "...", "verified": true},
    {"alg": "slh-dsa-shake-256f", "key_id": "...", "sig_b64": "...", "verified": true}
  ],
  "envelope_sha3_512": "sha3-512:..."
}
```

### Approved Algorithm Registry (No Custom Cryptography)
- **Hash:** `sha3-512` (FIPS 202)
- **Classical:** `ed25519` (RFC 8032)
- **NIST Lattice PQC (FIPS 204):** `ml-dsa-65`, `ml-dsa-87`
- **NIST Hash-Based PQC (FIPS 205):** `slh-dsa-shake-256f`, `slh-dsa-shake-256s`

Unapproved or custom algorithms fail closed (`verdict_trit = -1`).

## 3. PQC Backend Roadmap (`v2.5.0`, Non-Blocking for `v2.4.0`)

1. **Phase A (Draft / Non-Blocking in `v2.4.0`):** `sdk/python/t81/crypto_agility.py` defines the additive `SignatureEnvelope` (`t81.sig-envelope.v1`) and `CryptoEpochPolicy` (`{-1, 0, +1}` migration gate) without changing `docs/governance/PUBLIC_API_LOCK.json` or blocking `v2.4.0` external adoption.
2. **Phase B (`v3.2.0` — Implemented via OpenSSL 3.5+ Default Provider, Zero Custom PQC):** `OpenSslPqcBackend` in `sdk/python/t81/crypto_agility.py` integrates NIST **FIPS 204 (`ML-DSA-65`, `ML-DSA-87`)** and **FIPS 205 (`SLH-DSA-SHAKE-256f`, `SLH-DSA-SHAKE-256s`)** alongside `Ed25519` via OpenSSL 3.5+ (`openssl genpkey` / `pkeyutl -sign` / `-verify`), verified locally on OpenSSL 3.6.2 (`t81_crypto_agility_test` with real `Ed25519 + ML-DSA-65` and `Ed25519 + SLH-DSA-SHAKE-256f` hybrid envelopes and 1-byte tamper rejection; gracefully skipped on legacy OpenSSL < 3.5 runners).
3. **Phase C (`v2.5.0` — Hybrid `verify_dag` & `Axion` Epoch Enforcement):** Wire hybrid `Ed25519 + ML-DSA-65` verification into `t81 receipt export/inspect` and `axion_root.apl`.

## 4. `Axion` `{-1, 0, +1}` Crypto-Epoch Policy

`CryptoEpochPolicy` maps cryptographic migration directly onto T81's tri-state governance model:
- `permissive-classical`: any verified approved signature $\rightarrow$ `+1`.
- `quarantine-classical`: verified PQC $\rightarrow$ `+1`; verified classical-only `Ed25519` $\rightarrow$ **`0` (quarantine)** for explicit operator/human resolution; any failure $\rightarrow$ `-1`.
- `require-hybrid-pqc`: requires both verified classical + verified NIST PQC $\rightarrow$ `+1`; else `-1`.
- `require-hash-based-pqc`: requires verified FIPS 205 `SLH-DSA` $\rightarrow$ `+1`; else `-1`.

## 5. Non-Claims
- T81 does **not** invent custom ternary cryptography or claim to have reproduced undisclosed cryptographic weaknesses.
- All PQC implementations must pass official NIST KATs before leaving draft/experimental status.
