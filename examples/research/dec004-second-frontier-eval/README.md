# DEC-004 Second-Frontier Evaluation Harness (`v3.3.0`)

Preregistered 3-arm evaluation harness testing T81's stratified architecture (`DEC-004`) against a live `t81 mcp serve` process:

- **Arm A (Frontier Reference):** High-cost/high-latency baseline bound to the same security verdicts.
- **Arm B (Static Deterministic):** Fixed heuristic rule baseline without adaptive Plane 2 scoring.
- **Arm C (T81-Governed Local Advisor + Deterministic Fallback):** Plane 2 advisor strictly confined behind `t81.AdvisoryProposer` with mandatory Plane 0 preflight, short-circuiting on immutable/denied targets (`trit = -1`), and automatic deterministic fallback on low confidence or advisor failure.

## Pluggable Plane 2 Advisors (`local_advisor.py`)

1. **`--advisor synthetic` (default):** Offline CI-deterministic `<1 KB` linear scorer (`evidence_class: "synthetic_modeled"`).
2. **`--advisor subprocess --advisor-cmd "<cmd>"`:** Invokes any local CLI model/advisor over stdin/stdout JSON with zero filesystem write authority and real measured `advisor_latency_ms` (`evidence_class: "local_process_measured"`).
3. **`--advisor local-http --advisor-url http://127.0.0.1:11434/v1/chat/completions --advisor-model <name>`:** Connects to a local OpenAI-compatible server (`llama-server`, `ollama`) with loopback-only enforcement by default (`evidence_class: "local_http_measured"`).

## Reproducible Evidence Packets

```bash
python3 examples/research/dec004-second-frontier-eval/run_eval.py \
  --advisor synthetic \
  --out-packet ./dec004_packet
```

Writes `eval_report.json`, `raw_traces.jsonl`, and `packet_manifest.json` (`t81.eval-packet-manifest.v1`) with SHA3-512 digests verifiable offline via `verify_evidence_packet()`.

> **Evidence Boundary:** The default `synthetic` mode measures real `t81 mcp serve` governance decisions and fallback invariants, while Arm A/B cost and latency numbers are modeled reference controls. Only packets produced with real local models and matched external controls qualify as D2 promotion candidates subject to human review.
