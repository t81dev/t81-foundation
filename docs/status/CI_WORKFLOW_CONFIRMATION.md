# CI Workflow Confirmation

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [CI Workflow Confirmation](#ci-workflow-confirmation)
  - [December 29 confirmation](#december-29-confirmation)
  - [November 13 enforcement and CI audit](#november-13-enforcement-and-ci-audit)
  - [AI Experiments CI Workflow](#ai-experiments-ci-workflow)
    - [Triggers](#triggers)
    - [Gating](#gating)

<!-- T81-TOC:END -->


Status: Active
Last Updated: 2026-12-29


## December 29 confirmation

- The latest `main` run of `AI Experiments CI` (`49284778938`, 2026-12-14) succeeded. The stages gated on the `t81_ai` target were skipped in that run.
- `scripts/ci/check_ai_experiment_boundary.py` now uses the current repository layout and guards `research/experimental/ai/`.
- The six tracked status documents were reviewed on 2026-12-29. The freshness window is now 30 days for every document, with a warning from day 21.
- The earlier workflow never ran its `t81_ai` stages: Ninja lists targets as `t81_ai: phony`, which the probe did not match. Those stages also depended on the retired `experiments/ai/ux_tools/t81_ai` CLI, an uncommitted `model.gguf`, and signing keys that expired on 2026-06-30. The earlier workflow is preserved in `archive/records/status-history/ai-experiments-ci-2026-12-29.yml`.

## November 13 enforcement and CI audit

- **Retained PR #537 boundary limitation:** The merged PR #537 experiment found that the configured CanonFS text-policy hook allowed its denied, revoked, and malformed-policy output cases. Historical compliance notes do not establish enforcement at that boundary; no full inventory or system-wide security result is claimed.
- **Observed `AI Experiments CI` freshness failure on PR #782:** Run [43529007245](https://github.com/t81dev/t81-foundation/actions/runs/43529007245/job/132241756918) (job `132241756918`, `test-ai-experiments` at `c1fddc53dd03990b3475f5986ba4e53d8a12c00e`) failed at `Validate AI status document freshness` (`scripts/ci/check_ai_status_doc_freshness.py`) with `age_days=8 > max_age_days=7` on `docs/status/AI_RFC_BACKLOG.md`, `docs/status/CI_WORKFLOW_CONFIRMATION.md`, and `docs/status/CI_GATE_STATUS.md`.
- **Freshness gate ordering limitation:** Because `Validate AI status document freshness` executes before CMake configuration and test execution in `.github/workflows/ai-experiments-ci.yml`, stale status documents fail the entire `test-ai-experiments` job independently of the PR's code changes. Refreshing these documents does not alter `max_age_days=7` or establish that downstream AI stages pass before a run completes on the refreshed state.


## AI Experiments CI Workflow

This document confirms the active trigger and gating posture of `.github/workflows/ai-experiments-ci.yml` (`AI Experiments CI`).

### Triggers

- **Push:** Runs on `main` and `feature/ai-*` when changes match `research/experimental/ai/**`, `CMakeLists.txt`, `cli/cli/ai/**`, the AI CLI and phase-1 opcode sources, the AI CI scripts it runs, the workflow file itself, or any of the six tracked status documents.
- **Pull requests:** Runs on PRs to `main` touching the same path-filtered surface.
- **Manual:** `workflow_dispatch` is enabled.

### Gating

Every stage runs on each invocation.

1. `Enforce AI sandbox boundary` runs `scripts/ci/check_ai_experiment_boundary.py`.
2. `Validate AI status document freshness` checks all six documents. Stale documents fail when the change touches `research/experimental/ai/` and warn otherwise. Missing files, dates, or headings always fail.
3. CMake configures a Release build with `-DT81_ENABLE_AI_EXPERIMENTS=ON`.
4. `scripts/test_ai_simple.sh` checks `t81_ai --help` and the ready `t81 ai inference run` probe.
5. The RFC-0025 TLOADHASH tests, VM trace evidence, and RFC-0026 phase-1 opcode conformance and provenance checks run.

These stages passed locally on macOS arm64 on 2026-12-29. The reworked workflow has not yet run on GitHub Actions.
