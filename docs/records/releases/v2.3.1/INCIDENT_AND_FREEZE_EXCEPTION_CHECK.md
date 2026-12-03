# Severity 2/3 incident and freeze-exception check for v2.3.1

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Severity 2/3 incident and freeze-exception check for v2.3.1](#severity-23-incident-and-freeze-exception-check-for-v231)
  - [Repository search](#repository-search)
  - [GitHub search (read-only)](#github-search-read-only)
  - [Scheduled ledger failure (not classified as Severity 2 here)](#scheduled-ledger-failure-not-classified-as-severity-2-here)
  - [Other non-success check runs on the same SHA](#other-non-success-check-runs-on-the-same-sha)

<!-- T81-TOC:END -->


Status: Search recorded. Not a closure of an incident.
Evidence base: `e41e98c0de5bf307e2a64f95d218c1fc847ccd64`
Searched: 2026-11-30

`docs/governance/INCIDENT_RESPONSE.md` defines Severity 2 as a determinism
regression on a verified surface and Severity 3 as a freeze violation of
frozen boundary semantics or public API compatibility. Incident ids use
`INC-YYYYMMDD-<slug>`.

## Repository search

- No path matching `*INC-*`.
- No Markdown hit for an open incident body titled Severity 2 or Severity 3.
  The hits are the policy text in `INCIDENT_RESPONSE.md`,
  `RELEASE_DISCIPLINE.md`, and older audit sentences from 2026-02 and 2026-03.
- `git diff v2.3.0..e41e98c0` does not change `spec/tisc-spec.md` or any
  public header except the version macros in `include/t81/config.hpp`.
  `check_public_api_semver.py` passed for `2.3.1`. That version bump is the
  patch itself, not a recorded Severity 3 freeze break.

## GitHub search (read-only)

Repository labels (12): `bug`, `documentation`, `duplicate`, `enhancement`,
`good first issue`, `help wanted`, `invalid`, `question`, `wontfix`, `codex`,
`dependencies`, `github_actions`. There is no `freeze-exception` label, and
no label whose name contains freeze, determinism, incident, or severity.

Open issues: 2.

| Issue | Title |
| :--- | :--- |
| `#723` | H04-R03 correctness repair: missing CIs, random-access padding, Phase 4 retention |
| `#555` | Research inquiry: Overcoming CPU ternary decode overhead via Dual-Rail bitplanes & carry-save POPCNT |

`gh search issues --state open` for `determinism` returned `#555` only.
The same search for `Severity 2 OR Severity 3 OR INC-` returned no issues.
`gh issue list --label freeze-exception` returned no issues. That label does
not exist, so the empty list is "no such label," not a filtered subset of a
larger freeze-exception set.

Open pull requests at the same query: `#921`, `#919`, `#915`, and drafts
`#789`, `#790`, `#791`. None carry a `freeze-exception` label. `#789`–`#791`
remain the `AXION-AI-001` drafts. This check does not close them and does
not change `SCG-08` Gate 2, `F01`, `H01` / 10A, or `T81-AIOPT-001`.

## Scheduled ledger failure (not classified as Severity 2 here)

Check run `ledger / reproducibility dashboard` on this SHA: `completed` /
`failure`. Run `46482889028` (event `schedule`), job `142074641891`.

Log lines:

```
test check failed: (fs::exists(safetensors_fixture)) at tests/cpp/cli_contract_test.cpp:610
99% tests passed, 1 tests failed out of 442
	319 - t81_cli_contract_test_runner (Failed)
```

`tests/cpp/cli_contract_test.cpp` around line 610 requires
`models/tiny-random-llama-exported.safetensors`. `.gitignore` ignores
`models/`. The file is not in this checkout. `.github/workflows/repro-ledger.yml`
does not call `scripts/ci/provision_model_fixtures.sh`. `.github/workflows/ci.yml`
does, at the steps around lines 740, 1285, and 1532. The ledger job's ctest
step exited 8, so the later `t81lang_repro_gate.py` and `t3k_repro_gate.py`
steps in that workflow did not run.

This is a missing gitignored fixture in a CLI contract test. The local
bytecode hash gate on this SHA matched the committed hash. No
cross-platform byte mismatch was printed. It is not recorded here as a
Severity 2 verified-surface regression.

It is also not waived. `docs/product/RELEASE_DISCIPLINE.md` §4 says a
non-required failure needs an owner, a rationale, and a remediation date
before a waiver, and that a failure which intersects DCP or a verified
surface is release-impacting unless governance escalates it. This record
does not grant that waiver.

- [ ] PENDING: t81dev sign-off

Open, unmerged `#921` (`fix(ci): provision model fixtures before repro ledger tests`)
proposes adding the provision step to `repro-ledger.yml`. It is not part of
this records change and was not merged here.

## Other non-success check runs on the same SHA

| Check | Conclusion |
| :--- | :--- |
| `determinism / macos-arm64` | cancelled (job `142034119585`, run `46471461833`, steps array empty) |
| `determinism / cross-platform compare` | skipped |
| `experimental / ascend cann sanity` | skipped |
| `experimental / oneapi sycl sanity` | skipped |
| `experimental architectures / group anchor` | skipped |

`determinism / linux-x86_64` on that push run succeeded. The cancelled macOS
job means the compare job did not diff bytecode and trace hashes. This
record does not invent a cancel reason beyond the empty steps array.
