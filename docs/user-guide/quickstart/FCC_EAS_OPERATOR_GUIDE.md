# FCC Part 11 (EAS / IPAWS) AI-Governance Operator Guide

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [FCC Part 11 (EAS / IPAWS) AI-Governance Operator Guide](#fcc-part-11-eas--ipaws-ai-governance-operator-guide)
  - [1. Where T81 Fits in an AI-Assisted Broadcast Pipeline](#1-where-t81-fits-in-an-ai-assisted-broadcast-pipeline)
  - [2. Quick Run (`examples/fcc-eas-airlock/`)](#2-quick-run-`examplesfcc-eas-airlock`)
- [1. Run the end-to-end airlock demo (+1 RWT log, 0 approve + 0 reject/replay-lock,](#1-run-the-end-to-end-airlock-demo-+1-rwt-log-0-approve-+-0-rejectreplay-lock)
- [-1 § 11.45 tone/transmitter deny, offline Ed25519 bundle & inspection report)](#-1-§-1145-tonetransmitter-deny-offline-ed25519-bundle-&-inspection-report)
- [2. Validate a CAP 1.2 XML alert fail-closed](#2-validate-a-cap-12-xml-alert-fail-closed)
- [3. Run unit + end-to-end tests against native t81](#3-run-unit-+-end-to-end-tests-against-native-t81)
  - [3. Extension Seams for Broadcast Engineers](#3-extension-seams-for-broadcast-engineers)

<!-- T81-TOC:END -->


**Last Updated:** 2026-12-31 (`v4.1.0`)

> **Regulatory & Security Boundary:** T81 Foundation is an **experimental research instrument**, **not** an FCC Part 11 certified Emergency Alert System (EAS) encoder/decoder. T81 does **not** synthesize SAME FSK audio tones, replace FEMA IPAWS-OPEN X.509/XML-DSig PKI verification, or assume broadcaster legal liability. `Axion` enforces pre-side-effect **authorization** (`{-1, 0, +1}`); `CanonFS` `SHA3-512` digests and `RFC-00D4` Ed25519 receipts establish **integrity and signer authenticity**, not the semantic truth of external alert feeds.

---

## 1. Where T81 Fits in an AI-Assisted Broadcast Pipeline

Broadcasters experimenting with AI assistants for multilingual CAP 1.2 alert translation, plain-language summarization, accessibility captioning, or test-log automation face strict 47 CFR Part 11 constraints: an AI model must **never** transmit unreviewed live alerts, synthesize EAS Attention Signals, or alter transmitter/encoder settings.

T81 sits **in front of the AI agent** as an OS-independent, fail-closed control plane (`t81 mcp serve` + `t81 hook eval`):

| 47 CFR Part 11 Surface | T81 Verdict | Mechanism |
| :--- | :---: | :--- |
| Routine `RWT`/`RMT` log formatting (`logs/**`) & non-broadcast drafts (`drafts/**`) | **`+1` Allow** | Atomic `t81.tx_commit` + signed `RFC-00D4` receipt |
| Live CAP 1.2 alerts, AI translations/captions (`broadcast_queue/**`), FIPS/routing edits (`station_config/**`) | **`0` Defer** | Zero-mutation `CanonFS` quarantine; human broadcast engineer runs `t81 receipt diff` + `approve` or `reject` (single-resolution replay lock) |
| **47 CFR § 11.45** false/simulated tones (`853 Hz`/`960 Hz`, `ZCZC-`, `NNNN`, `play-attention-signal`, `eas-transmit`), XXE/expired/unsigned CAP XML, `transmitter/**` or `axion_root.apl` writes | **`-1` Deny** | Fail-closed pre-side-effect block (`t81 hook eval --trit-exit-codes` exits `1`) |
| **47 CFR § 11.35 / § 11.61** inspection audit trail | **Audit Packet** | `t81 receipt export` + offline `t81 receipt inspect --bundle`, `EAS_INSPECTION_REPORT.md`, and `eas_inspection_log.jsonl` (supplements the station's certified EAS log) |

---

## 2. Quick Run (`examples/fcc-eas-airlock/`)

```bash
# 1. Run the end-to-end airlock demo (+1 RWT log, 0 approve + 0 reject/replay-lock,
#    -1 § 11.45 tone/transmitter deny, offline Ed25519 bundle & inspection report)
python3 examples/fcc-eas-airlock/eas_airlock_workbench.py demo --out build/fcc-eas-demo

# 2. Validate a CAP 1.2 XML alert fail-closed
python3 examples/fcc-eas-airlock/eas_airlock_workbench.py validate-cap alert.xml --lane broadcast_queue

# 3. Run unit + end-to-end tests against native t81
T81_BIN="$PWD/build/t81" python3 -m unittest examples/fcc-eas-airlock/test_eas_airlock_workbench.py -v
```

---

## 3. Extension Seams for Broadcast Engineers

The reference workbench in [`examples/fcc-eas-airlock/eas_airlock_workbench.py`](../../../examples/fcc-eas-airlock/eas_airlock_workbench.py) leaves clean, zero-dependency seams for downstream station integration (in a separate repository depending on `t81>=4.0.0,<5.0.0`):

1. **`IpawsSignatureVerifier` protocol:** Replace the default `StructuralSignaturePresenceVerifier` with a verifier wired to your certified EAS decoder or FEMA IPAWS-OPEN X.509/XML-DSig trust store + CRL/OCSP checks. Returning `(False, reason)` fails closed (`trit = -1`).
2. **Plane 2 AI Proposer (`t81.AdvisoryProposer`):** Wrap any local or frontier translation/captioning model behind `t81.AdvisoryProposer` so proposals have zero direct write authority and fall back deterministically to the original English NWS CAP text on denial or timeout.
3. **Station Log Archival:** Forward `eas_inspection_log.jsonl` and exported `RFC-00D4` forensic bundles into your station's 2-year retention archive alongside the certified EAS encoder/decoder log.
