# CI Optimizations

## Apply (one command)

```bash
git apply scripts/ci/ci_optimizations.patch
git add .github/workflows/ci.yml
git commit -m "ci: apply concurrency, path filters, and stable ccache keys"
git push
```

## What this changes

1. **Concurrency cancel** — superseding PR runs cancelled
2. **Stable ccache keys** — content hashes instead of `github.ref`
3. **`changes` job** — path filter via dorny/paths-filter (pinned)
4. **Heavy-lane gating** — sanitizers/fuzzing/benchmarks skip on docs-only PRs

Primary matrix, spec-and-docs, and determinism gates stay always-on.
