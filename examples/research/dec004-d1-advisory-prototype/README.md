# DEC-004 Horizon D1 — Bounded Plane 2 Advisory Prototype

This directory contains a minimal, self-contained **Plane 2 advisory-only prototype** (`d1_regime_advisor.py`) governed by `DEC-004` (`docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md`).

## Invariants Demonstrated

1. **Zero Direct Plane 2 → Plane 0 Write Authority:** Every edit goes through `t81.AdvisoryProposer` → `t81.McpClient` → native C++ `t81 mcp serve` (`tx_begin(isolated=True)` / `tx_commit`).
2. **Immutable Boundary Short-Circuit:** Attempting to target `axion_root.apl` terminates in `t81.policy_preflight` with `model_invoked = False` and `trit = -1`.
3. **Confidence-Gated Deterministic Fallback:** Low-confidence proposals (`confidence < 0.65`) or advisor errors automatically invoke the deterministic fallback with identical `Axion` policy enforcement.
4. **Comparative Evidence Discipline:** Uses `t81.eval_compare.compare_providers` to compare the D1 prototype against a static baseline on identical tasks.

## Run

```bash
PYTHONPATH=sdk/python python3 -m unittest tests/python/test_dec004_d1_advisory.py -v
```

> **Scope Notice:** This is an experimental Plane 2 prototype, not a production system or a claim of general neural/ternary hardware advantage.
