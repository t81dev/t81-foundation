# CI Optimizations

## One-command apply (recommended)

```bash
bash scripts/ci/install_optimized_ci.sh
git add .github/workflows/ci.yml
git commit -m "ci: apply concurrency, path filters, and stable ccache keys"
git push
```

This reconstructs the full optimized `.github/workflows/ci.yml` from the compressed payloads in `scripts/ci/`.

Alternatives:
- `git apply scripts/ci/ci_optimizations.patch`
- `python3 scripts/ci/apply_ci_optimizations.py .github/workflows/ci.yml`

## What changes

1. Concurrency cancel for superseded PR runs
2. Stable content-hash ccache keys
3. Path-filter `changes` job (dorny/paths-filter, pinned)
4. PR gating for sanitizers, fuzzing, benchmarks on heavy path changes only

Primary matrix, spec-and-docs, and determinism gates remain always-on.
