# T81 Substrate / Ecosystem Boundary (`v4.0.0`)

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 Substrate / Ecosystem Boundary (`v4.0.0`)](#t81-substrate--ecosystem-boundary-`v400`)
  - [Purpose](#purpose)
  - [What Stays Permanently Inside `t81-foundation` (The Bedrock)](#what-stays-permanently-inside-`t81-foundation`-the-bedrock)
  - [What Belongs in External Repositories (Built ON T81)](#what-belongs-in-external-repositories-built-on-t81)
  - [Starter Templates](#starter-templates)

<!-- T81-TOC:END -->


Status: Active
Last Updated: 2026-12-29
Maturity: Stable

Architectural guidance aligned with `PUBLIC_API_LOCK.json` `4.1.0` and `SUBSTRATE_CONTRACTS.json` `4.1.0` (boundary established at `v4.0.0` `d9d27885`). This file does not move IDE plugins, CI actions, orchestrators, dashboards, external evaluation campaigns, or hardware targets into this repository.

## Purpose

`t81-foundation` is the deterministic, fail-closed **substrate**. From `v3.3.0` onward, higher-level applications, IDE integrations, orchestrators, and external evaluation campaigns should live in **separate repositories** that depend on `t81` through its locked contracts rather than widening `t81-foundation`.

## What Stays Permanently Inside `t81-foundation` (The Bedrock)

| Layer | Locked Surface | Contract / Lock |
| :--- | :--- | :--- |
| Deterministic VM & ISA | `TISC v1.9.0` (209 opcodes), `T81VM`, Dual-Rail `(P, N)` | Frozen opcode registry |
| Public C++ Headers | `include/t81/**/*.hpp` | `docs/governance/PUBLIC_API_LOCK.json` |
| Policy & Storage | `Axion` fail-closed engine (`-1` / `0` / `+1`), `CanonFS` (SHA3-512) | `RFC-00D1` (accepted) |
| Cryptographic Custody | Ed25519 + NIST PQC (`ML-DSA`, `SLH-DSA`) envelopes, `crypto-epoch:` floor | `RFC-00D4`, `RFC-00D9`, and the `sig_envelope_verify` contract in `docs/governance/SUBSTRATE_CONTRACTS.json`. `RFC-00D4-PQC` remains a draft addendum. |
| Control-Plane CLI & MCP | 17-tool native C++ MCP server, `t81 hook eval`, `t81 receipt *`, `t81 env doctor --smoke` | `RFC-00D8`, `docs/governance/SUBSTRATE_CONTRACTS.json` |
| Python SDK | `sdk/python/t81/` (`t81` package, `CPython 3.9–3.14`) | `docs/governance/SUBSTRATE_CONTRACTS.json` |
| Formal & Research Governance | TLA+ invariants (`spec/formal/`), Research Commons, active holds | `AGENTS.md`, `CURRENT_STATE.json` |

## What Belongs in External Repositories (Built ON T81)

- **IDE & Editor Integrations:** VS Code / Cursor / Claude Code extensions consuming `t81 hook eval` and `t81 mcp serve`.
- **CI/CD & Supply-Chain Actions:** Reusable GitHub Actions / GitLab templates invoking `t81 receipt inspect`, `verify-handoff`, `verify-envelope`, and `verify-packet`.
- **Multi-Agent Orchestrators & Dashboards:** Higher-level UIs and schedulers exchanging `t81.federated-handoff.v1` bundles.
- **External Model Evaluation Campaigns:** Real local/frontier LLM benchmarks producing `t81.eval-packet-manifest.v1` packets verified offline via `t81 receipt verify-packet`.
- **Experimental Hardware / OS / Network Targets:** Activated only on external device/silicon data or dedicated downstream repos.

## Starter Templates

- Airlock CI & coding-agent starter: `examples/agent-airlock-kit/`
- External repository starter: `examples/external-consumer-template/`
