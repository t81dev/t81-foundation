# CI Optimizations (concurrency, path filters, stable ccache)

Branch tooling lands three ways to apply the same transforms to `.github/workflows/ci.yml`:

1. **Unified diff** (preferred one-liner)
2. **Python patcher** (idempotent, good for re-runs)
3. Manual edits (see sections below)

## Apply (preferred)

```bash
git apply scripts/ci/ci_optimizations.patch
# or:
python3 scripts/ci/apply_ci_optimizations.py .github/workflows/ci.yml

git add .github/workflows/ci.yml
git commit -m "ci: apply concurrency, path filters, and stable ccache keys"
git push
```

## What changes

1. **Concurrency cancel** — superseding PR runs on the same ref are cancelled (`cancel-in-progress` only for `pull_request`).
2. **Stable ccache keys** — replace `github.ref` with content hashes of CMake/source trees so cache hits work across PRs.
3. **`changes` job** — `dorny/paths-filter` (pinned SHA) emits `code` / `heavy` outputs.
4. **Heavy-lane gating** — on PRs, `sanitizers`, `fuzzing`, and `benchmarks` run only when `heavy` paths change. They always run on `push` to `main`, `schedule`, and `workflow_dispatch`.

Primary matrix, `spec-and-docs`, and determinism gates remain always-on.

## Pins

- `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1`
- `dorny/paths-filter@de90cc6fb38fc0963ad72b210f1f284cd68cea36` (v3.0.2)
- existing `actions/cache` pin unchanged
