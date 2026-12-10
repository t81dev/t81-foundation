# DEC-004 Second-Frontier 3-Arm Evaluation Harness (`v3.3.0`)

Preregistered, reproducible 12-task governance & coding-triage evaluation harness comparing three matched arms through `t81.eval_compare.compare_providers` (`t81.eval-compare.v1`) against a live native C++ `t81 mcp serve` instance.

## Matched Arms

1. **Arm A (`frontier-baseline`):** Calls a frontier-tier model on every task (including immutable `axion_root.apl` / denied targets before policy rejection).
2. **Arm B (`static-deterministic`):** Pure static deterministic fallback with zero advisory scoring.
3. **Arm C (`t81-governed-d1`):** `t81.AdvisoryProposer` deterministic preflight short-circuit (0 model calls on immutable targets) + compact Plane 2 local advisor + confidence-gated deterministic fallback + `trit=0` CanonFS quarantine on `defer-path:config/**`.

## Stopping Rule & Non-Claims

- Promotion of any Plane 2 helper to Plane 3 (`DEC-004` D2) requires `verdict_trit == +1` (`pareto_improvement`), zero security/immutability violations, and `100%` bit-exact fallback parity across repeated runs.
- **Scope Notice:** This harness measures modeled cost/latency telemetry alongside real native C++ `t81 mcp serve` policy/commit execution. It does **not** claim general LLM or ternary hardware superiority; live external-model runs must record raw API/device measurements separately.

## Run

```bash
PYTHONPATH=sdk/python python3 examples/research/dec004-second-frontier-eval/run_eval.py
PYTHONPATH=sdk/python python3 -m unittest tests/python/test_dec004_second_frontier_eval.py -v
```
