# Continuity register changelog

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Continuity register changelog](#continuity-register-changelog)

<!-- T81-TOC:END -->


- **2026-10-25 / 1.0.0:** Preserve user charter 1.0 unchanged. Add pinned six-repository source inventory and eight-entry H01–H08 register. Recover earlier Foundation legacy objects, a corroborated language extraction and a documented VM adaptation boundary. Reproduce isolated arithmetic counterexamples and exact H01 finite-capacity costs. Select H04-R01 with fixed/adaptive binary and ternary controls. Append session handoff. Preserve prior research/CI reports and their failed results; do not reinterpret missing artifacts as verified evidence.

Future entries must identify revised hypotheses, old and new falsifiers, changed source pins, evidence provenance and reasons for revision. Do not replace an earlier failed claim with a success story without recording the change.

- 2026-10-25: H04-R02 independent integration audit recovers local H04-R01,
  preserves prior invalid reports, corrects cost/DP/crossover contracts and
  implements reversible Base-243 packing. Conditional findings leave H04 open;
  see experiments/h04_r02_adaptive_representation/RESULTS.md.
- 2026-12-18: Add ARCH-003 external evidence watch (observation only).
  QEMU 11.2.0, the arm64 fp-stress KVM series, and the CCA Realm v8 series
  were re-checked against primary or mirrored archives; the CCA item was
  corrected from v7 to v8. None closes the host-suspend gap. H05
  `HOST_CLOCK_ENFORCEMENT_BLOCKED` and ARCH-003 authorization are unchanged.
  See ARCH003_EXTERNAL_EVIDENCE_WATCH.md.
- 2026-12-18: Add the ternary substrate conformance kit v0.1.0
  (research/experiments/ternary_substrate_kit/), an experimental,
  correctness-only corpus for the RFC-0055 conformance requirement. No
  hypothesis status, falsifier or hold changes; no performance measurement.
  It surfaced one discrepancy (T81BigInt::str() renders negatives as
  sign-magnitude), recorded as a proposed Commons record without changing
  the frozen headers.
- 2026-12-28: Re-pin the substrate kit discrepancy to origin/main
  `cc82b445a`. Keep `T81BigInt::str()` unchanged under the frozen
  `include/t81/**` lock. ARCH-003 host-suspend gap and H05
  `HOST_CLOCK_ENFORCEMENT_BLOCKED` remain unresolved. No hypothesis
  status, falsifier, or hold changes.
