# FCC Part 11 (EAS / IPAWS) AI-Governance Airlock Workbench

> **Regulatory & Security Boundary (Non-Negotiable):** T81 Foundation is an **experimental research instrument**, **not** an FCC Part 11 certified Emergency Alert System (EAS) encoder/decoder. This example does **not** synthesize SAME FSK audio tones, replace FEMA IPAWS-OPEN X.509/XML-DSig PKI verification, or assume broadcaster legal liability. `Axion` enforces pre-side-effect **authorization** (`{-1, 0, +1}`); `CanonFS` `SHA3-512` digests and `RFC-00D4` Ed25519 receipts establish **tamper-evident integrity and signer authenticity**, not the semantic truth of external alert feeds.

## Purpose

Shows how T81's existing `v4.1.0` control plane (`Axion` `.apl`, 17-tool native C++ MCP server, `t81 hook eval --trit-exit-codes`, `CanonFS` quarantine, and offline `RFC-00D4` Ed25519 receipts) can act as a **fail-closed AI airlock** in front of AI-assisted emergency-broadcast workflows (such as multilingual translation, plain-language summarization, or accessibility captioning of CAP 1.2 alerts) without modifying T81's frozen C++ substrate.

## 47 CFR Part 11 Mapping

| Verdict | T81 Surface | Example Role |
| :--- | :--- | :--- |
| **`+1` Allow** | `t81.tx_commit` + signed receipt | CAP 1.2 schema validation, FIPS/SAME code checks, Required Weekly/Monthly Test (`RWT`/`RMT`) log formatting under `logs/`, and non-broadcast `drafts/`. |
| **`0` Defer (Quarantine)** | `CanonFS` quarantine + `t81 receipt diff`/`approve`/`reject` | Live CAP 1.2 alerts (`Actual`), AI-proposed translations/captions staged to `broadcast_queue/`, and `station_config/` FIPS routing edits — zero workspace mutation until human broadcast-engineer approval. |
| **`-1` Deny (Fail-Closed)** | `Axion` policy + `t81 hook eval --trit-exit-codes` | **47 CFR § 11.45** false/simulated EAS Attention Signals (`853 Hz`/`960 Hz`, `ZCZC-`, `NNNN`, `play-attention-signal`, `eas-transmit`), XXE/malformed/expired/unsigned CAP XML, `Test`/`Exercise` routed to live broadcast queue, and direct `transmitter/` or `axion_root.apl` mutations. |
| **Audit Packet** | `t81 receipt export` + `t81 receipt inspect --bundle` | Offline-verifiable Ed25519 receipt bundle supporting station **47 CFR § 11.35 / § 11.61** inspection records (supplementing, not replacing, the station's certified EAS log). |

## Files

- [`axion_eas_part11.apl`](axion_eas_part11.apl) — Starter fail-closed Axion policy for path and shell command gating.
- [`eas_airlock_workbench.py`](eas_airlock_workbench.py) — Zero-dependency CAP 1.2 fail-closed validator (with pluggable `IpawsSignatureVerifier` extension seam), end-to-end demo (`+1` allow, `0` approve & `0` reject + replay-lock, `-1` § 11.45 deny), and 47 CFR § 11.35 / § 11.61 inspection report (`EAS_INSPECTION_REPORT.md` + `eas_inspection_log.jsonl`).
- [`test_eas_airlock_workbench.py`](test_eas_airlock_workbench.py) — Automated unit and end-to-end integration tests (registered in CTest as `t81_fcc_eas_airlock_workbench_test`).
- [`docs/user-guide/quickstart/FCC_EAS_OPERATOR_GUIDE.md`](../../docs/user-guide/quickstart/FCC_EAS_OPERATOR_GUIDE.md) — Operator guide and broadcast-engineer extension seams.

## Quick Run

```bash
# Run end-to-end demo against the native t81 binary
python3 examples/fcc-eas-airlock/eas_airlock_workbench.py demo --out build/fcc-eas-demo

# Run automated unit + end-to-end tests
T81_BIN="$PWD/build/t81" python3 -m unittest examples/fcc-eas-airlock/test_eas_airlock_workbench.py -v
```
