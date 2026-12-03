# SCG-08 Gate 2 authorization criteria

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [SCG-08 Gate 2 authorization criteria](#scg-08-gate-2-authorization-criteria)
  - [Criteria that are still unmet](#criteria-that-are-still-unmet)
  - [What a future signature would still have to forbid](#what-a-future-signature-would-still-have-to-forbid)
  - [Present decision](#present-decision)

<!-- T81-TOC:END -->


> **Superseding Maintainer Decision Notice (2026-12-02):** The historical 2026-11-29 unsigned criteria below are preserved intact as audit history. On `2026-12-02T07:08:41-05:00`, maintainer `@t81dev` ratified `RFC-00E1`, formally accepted Gate 1 (reconciling the Phase 0 charter harness path), and signed bounded Gate 2 authorization for **Campaign Option A** ($10^7$ contiguous carry-chain steps + 5-band Tier 2 evaluation under frozen falsifiers) in [`../2026-12-02-scg08-gate2-option-a/AUTHORIZATION_DECISION.md`](../2026-12-02-scg08-gate2-option-a/AUTHORIZATION_DECISION.md).

**Status (at 2026-11-29 snapshot): UNSIGNED PROPOSAL. Gate 2 was STRICT NO-GO at this snapshot. This file itself is not a signature.**

A later maintainer decision is the only thing that can move Gate 2. The decision has to name the campaign, the budget, and the exact source revision. Until that decision exists, no statistical campaign, latency distribution, or hardware timing run is authorized.

## Criteria that are still unmet

These are the conditions already required by `docs/research/continuity/SCG08_RECONCILIATION_REPORT_20261111.md` steps 2–5 and by `RFC-00E1`. None is satisfied by the 2026-11-29 read.

1. **RFC-00E1 is still draft.** Ratifying it is a separate maintainer act. This packet does not edit `spec/`.
2. **Formal Gate 1 acceptance is still withheld.** The implemented harness and a passing smoke test are not that acceptance. The Phase 0 charter still says Gate 1 was not granted, and it still points at a source path that is not in the tree.
3. **The preregistered campaign shape is unchosen.** The reconciliation report leaves Option A (`10^7` contiguous steps) and Option B (136,500 clustered sequences) as alternatives. A Gate 2 signature has to pick one before any run. It also has to freeze the falsifiers already written in the Phase 0 charter, including the Tier 1 intervals and the `> 2.0×` operations-per-bit closure rule, rather than adjusting them after data exist.
4. **Historical evidence generation is still unverified.** `evidence_generation_sha` is null in the Gate 1 report's account. A campaign may not treat `gate1_evidence_record.json` as the campaign result.
5. **The signature has to be attributable.** A merge, a CI pass, or a record in this directory does not supply it.

## What a future signature would still have to forbid

- Rewriting the retained 179-trial historical artifact to match a new host's Tier 1 smoke printout.
- Using the Gate 1 ceiling of 1,000 `record_trial()` calls as if it were the campaign budget.
- Reporting host timing as native ternary silicon cost.
- Changing `W_ops`, the evidence schema, or `include/t81/**` inside the campaign authorization.
- Treating a Gate 2 result as an H01 or Investigation 10A physical result.

## Present decision

**NO-GO.** No campaign binary is authorized. The next lawful SCG-08 act, if one is wanted, is a human signature on these criteria or a written refusal of them. This packet supplies neither.
