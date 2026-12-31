# AI CLI Milestone Evidence

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [AI CLI Milestone Evidence](#ai-cli-milestone-evidence)
  - [Purpose](#purpose)
  - [Current Milestone](#current-milestone)
  - [Runnable Evidence](#runnable-evidence)
  - [Contract Evidence](#contract-evidence)
  - [What This Does Not Yet Prove](#what-this-does-not-yet-prove)
  - [Related Status Docs](#related-status-docs)
  - [Build Evidence](#build-evidence)

<!-- T81-TOC:END -->


Status: Active
Last Updated: 2026-12-29
Authority: `cli/cli/ai/ai_cli_shared.cpp`, `tests/cpp/cli_contract_test.cpp`, `examples/ai-and-inference/model-load-canonfs/`

## Purpose

This document records the current milestone evidence for the `t81 ai` command
family, with emphasis on the strict deterministic native inference lane.

## Current Milestone

The old milestone of proving that `t81 ai inference run` can execute a real
native path is complete for the strict deterministic `t81_reference_vm` lane.

What is real today:

- a bounded native inference lane exists for `t81 ai inference run`
- the lane is tokenizer-aware for the current narrow Llama-shaped path
- the lane now carries hidden-tensor, q/k, forward-state, and combined
  architecture-state evidence across decode steps
- the checked-in bounded horizon now reaches 4 decode steps
- the fourth step is a distinct deep architecture-state mode, not just a longer
  repeat of the earlier steps
- the payload now exposes explicit readiness/evidence posture through:
  - `ready`
  - `guarded`
  - `degraded`

## Runnable Evidence

Checked-in proof points:

- `ready`:
  [run_ready_ai_probe.sh](../../examples/ai-and-inference/model-load-canonfs/run_ready_ai_probe.sh)
- `guarded`:
  [run_guarded_ai_probe.sh](../../examples/ai-and-inference/model-load-canonfs/run_guarded_ai_probe.sh)
- `degraded`:
  [run_degraded_ai_probe.sh](../../examples/ai-and-inference/model-load-canonfs/run_degraded_ai_probe.sh)
- bounded forward/architecture-state lane:
  [run_forward_state_ai_probe.sh](../../examples/ai-and-inference/model-load-canonfs/run_forward_state_ai_probe.sh)

The current bounded forward-state probe demonstrates:

- `generated_tokens: 4`
- `bounded_horizon_steps: 4`
- `bounded_horizon_remaining: 0`
- `bounded_horizon_utilization: 1`
- `bounded_horizon_reached: true`
- `termination_reason: "deep_architecture_state_horizon_reached"`
- a later `architecture_state_feedback_state_transition.v1`
- a deeper fourth-step
  `architecture_state_deep_feedback_state_transition.v1`

## Contract Evidence

Relevant contract coverage:

- [cli_contract_test.cpp](../../tests/cpp/cli_contract_test.cpp)

Relevant implementation surface:

- [ai_cli_shared.cpp](../../cli/cli/ai/ai_cli_shared.cpp)

## What This Does Not Yet Prove

This milestone does not mean that T81 already has a finished general-purpose
interactive native inference runtime.

What is still missing:

- reusable runtime-state extraction beyond CLI-shaped glue
- a more general intermediate-state object beyond the current bounded
  compiled-literal carry path
- extension beyond the current bounded 4-step horizon only after that reusable
  state exists
- promotion from the current bounded decode lane to a true greedy decode path
- convergence of `benchmark run` and `policy test` onto that same reusable
  native execution path

## Related Status Docs

- [archive/AI_CLI_IMPLEMENTATION_MATRIX.md](archive/AI_CLI_IMPLEMENTATION_MATRIX.md)
- [AI_RFC_BACKLOG.md](AI_RFC_BACKLOG.md)
- [../BUILDABLE_NEXT_STEPS.md](../BUILDABLE_NEXT_STEPS.md)

## Build Evidence
- `AI Experiments CI` checks this document's freshness and required headings through `scripts/ci/check_ai_status_doc_freshness.py` and runs `run_ready_ai_probe.sh` through `scripts/test_ai_simple.sh`.
- On 2026-12-29, `run_ready_ai_probe.sh` ran locally on macOS arm64 against the `fix/substrate-ci-kit-continuity` build and reported `"status": "pass"`. The guarded, degraded, and forward-state probes were not re-run in this review.
