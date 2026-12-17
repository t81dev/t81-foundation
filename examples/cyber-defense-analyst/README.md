# Cyber Defense Analyst Workbench (CISA Work Role 511)

Operational starter kit and zero-dependency Python workbench mapping the [CISA Cyber Defense Analyst (Work Role Code 511)](https://www.cisa.gov/careers/work-rolescyber-defense-analyst) core tasks onto T81 Foundation's implemented `v4.0.0` control-plane primitives (`t81 mcp serve`, `t81 hook eval`, `t81 receipt`, `t81 canonfs fsck`, and `t81.McpClient`).

See the full role-perception and task-mapping guide in [`docs/user-guide/quickstart/CYBER_DEFENSE_ANALYST_GUIDE.md`](../../docs/user-guide/quickstart/CYBER_DEFENSE_ANALYST_GUIDE.md).

## Quickstart & Exact Commands

```bash
# 1. Targeted local build of the native `t81` CLI
cmake --build build --target t81 -j4

# 2. Run the full end-to-end SOC shift simulation
python3 examples/cyber-defense-analyst/analyst_workbench.py demo --out build/cda-shift-demo

# 3. Inspect the generated shift outputs
cat build/cda-shift-demo/daily_shift_report.md
cat build/cda-shift-demo/escalation_packet/ESCALATION_BRIEF.md
head -n 3 build/cda-shift-demo/siem_events.jsonl

# 4. Verify the air-gapped Tier-2 escalation bundle offline
./build/t81 receipt inspect --bundle build/cda-shift-demo/escalation_packet/forensic_bundle --json

# 5. Run the automated verification test suite
python3 -m unittest examples/cyber-defense-analyst/test_analyst_workbench.py -v
```

## Subcommands (`analyst_workbench.py`)

| Subcommand | CISA 511 Tasks Enabled | What It Does |
| :--- | :--- | :--- |
| `triage` | `T0258`, `T0260` | Non-mutating `t81.policy_preflight`, `t81 hook eval` shell gating, and `t81.gate_check` KEV/manifest tamper evaluation. |
| `summary` | `T0164`, `T0198`, `T0166`, `T0259` | Reads `.t81_receipt_ledger` + `t81 canonfs fsck`, writes a Daily Cyber Defense Shift Summary (Markdown + JSON) and ECS-friendly SIEM correlation JSONL (`t81.cda.siem-event.v1`). |
| `escalate` | `T0155`, `T0043` | Exports an offline-verifiable `RFC-00D4` Ed25519 forensic bundle (`t81 receipt export`), verifies it offline (`t81 receipt inspect --bundle`), attaches staged quarantine diff if present, and generates `escalation_packet.json` + `ESCALATION_BRIEF.md`. |
| `demo` | All of the above | Runs an 8-act shift simulation covering `+1` benign playbook edit, `0` quarantined firewall egress widening, `-1` blocked secret access, `-1` CISA KEV hard-block, `PreToolUse` `curl` block, distinct-analyst separation-of-duties rejection, offline escalation bundle export, and daily shift reporting. |

## Claims Allowed vs. Not Allowed

**Allowed (directly exercised by `test_analyst_workbench.py` against `build/t81`):**
- Pre-side-effect three-valued gating (`+1 Allow`, `0 Quarantine`, `-1 Deny`) across paths, shell commands (`t81 hook eval`), KEV/advisory clauses (`kev-block:` / `defer-advisory:`), and `SHA3-512` manifest digest checks.
- Zero live-file mutation on `0` Defer/Quarantine and `-1` Deny, plus distinct-approver separation-of-duties enforcement on quarantine resolution.
- Offline-verifiable Ed25519 (`RFC-00D4`) forensic escalation bundles that fail closed on 1-byte tampering.
- Deterministic Daily Shift Summaries and structured SIEM JSONL records emitted from verified receipt ledgers.

**Not Allowed:**
- T81 is **not** a SIEM, IDS/IPS, NDR, packet sniffer, or EDR; network traffic analysis (`T0023`, `T0214`, `T0293`, `T0297`) stays in external security tooling.
- `RFC-00D4` signatures and `CanonFS` hashes verify **integrity and authenticity** of recorded evaluations; they do not establish provenance truth of external sensor/agent inputs or production certification.
