# Release packet for v2.3.1

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Release packet for v2.3.1](#release-packet-for-v231)
  - [DCP Compliance Summary](#dcp-compliance-summary)
  - [Determinism Hash Summary](#determinism-hash-summary)
  - [Structural Integrity Status](#structural-integrity-status)
  - [Required-Context Verification](#required-context-verification)
  - [Release Decision Gate](#release-decision-gate)
  - [Experimental Changes Summary](#experimental-changes-summary)
  - [Surface Boundary Classification](#surface-boundary-classification)
  - [Governance scripts (all exit 0 on the evidence SHA)](#governance-scripts-all-exit-0-on-the-evidence-sha)
  - [Tag](#tag)
  - [Cross-References](#cross-references)

<!-- T81-TOC:END -->


> **Release-Train Addendum (2026-12-02, `@t81dev`):** Subsequent to the initial `e41e98c0` evidence read below, `main` integrated `#921`, `#925` (`fc1c8800b`), `#931` (`c08b321f8`), `#935` (`f6a90d760`), `#934` (`b6994753a`), `#933` (`57fbb04c5`), and the `v2.3.1` release train (`#927`, `#937`, `#926`, `#936`, `#923`, `#915`, `#938`, `#922`) with `git diff v2.3.0..HEAD -- include/` restricted strictly to the `2.3.1` version macro (`PUBLIC_API_LOCK.json` digest `3258c72a23445b7d80729d8e2e3cf9b50e3ab6812fb050a12f936284fd9aa888`). Maintainer `@t81dev` authorized tagging `v2.3.1` once post-merge `main` CI completes green. Historical `e41e98c0` observations below are preserved unaltered.

Status: Evidence packet. Decision not stamped in original `e41e98c0` read (see 2026-12-02 addendum above).
Template: `.github/RELEASE_TEMPLATE.md`
Evidence base: `e41e98c0de5bf307e2a64f95d218c1fc847ccd64`
Packet time (UTC): 2026-11-30T19:26:37Z
Owner of the unsigned boxes: t81dev

This packet fills the template from commands and API reads. It does not
create a tag, publish a wheel, or merge.

Companion records:

- [CODE_FREEZE_RECORD.md](CODE_FREEZE_RECORD.md)
- [DETERMINISM_SURFACE_REGISTRY_REVIEW.md](DETERMINISM_SURFACE_REGISTRY_REVIEW.md)
- [STRUCTURAL_AND_VERIFIED_SURFACE_RERUN.md](STRUCTURAL_AND_VERIFIED_SURFACE_RERUN.md)
- [INCIDENT_AND_FREEZE_EXCEPTION_CHECK.md](INCIDENT_AND_FREEZE_EXCEPTION_CHECK.md)
- [commands.txt](commands.txt)

## DCP Compliance Summary

- DCP scope reviewed: [x] yes [ ] no
  Read `docs/product/DETERMINISTIC_CORE_PROFILE.md` and compared
  `git diff --name-only v2.3.0..e41e98c0` to registry §3. DCP-included
  surfaces that the diff touches are the VM interpreter and the public
  version macros. Detail is in the registry review. Review is not a
  certification stamp.
- Determinism Surface Registry state reviewed: [x] yes [ ] no
  `docs/governance/DETERMINISM_SURFACE_REGISTRY.md` was read and not edited.
- Freeze exceptions open for release scope: [x] none [ ] present (must be resolved)
  No `freeze-exception` label exists on the repository (12 labels listed in
  the incident check). No open issue or pull request carried that label.
  The code-freeze declaration itself is still unsigned.

## Determinism Hash Summary

- Repro gate run command: `python3 scripts/ci/t81lang_repro_gate.py --t81-bin /tmp/t81-v231-build/t81 --fixtures-dir tests/fixtures/t81lang_determinism --workdir /tmp/t81-v231-build/t81lang-repro --hash-out /tmp/t81-v231-build/t81lang-repro/hash.txt --expected-hash-file tests/fixtures/t81lang_determinism/t81lang_repro_hash.txt`
- Hash reference files:
  - `tests/fixtures/t81lang_determinism/t81lang_repro_hash.txt`
    contents `ea52b9edf85a7392f2fb49814253d4f2972a79ee205a8be8246f1c40356dff71`
  - `tests/fixtures/t81lang_determinism/t81lang_ast_ir_repro_hash.txt`
    contents `c569323ddf2ec5cfe923597d5b365f85d479955fc81db3f2210fc13658cccd8f19085233517d8e9833ded1f973febd3c72ed91c9d0ee58e1a777852612d385f7`
- Result: [x] match [ ] mismatch

The bytecode gate printed that hash for 21 fixtures and exited 0.
`e2e_ast_ir_canonical_determinism_test` exited 0
(`e2e ast/ir canonical determinism test passed!`). It checks the SHA3-512
aggregate against the second file and does not print the digest on success.
Host: Linux 6.12.113+ x86_64, GCC 13.3.0, CMake 3.28.3, Python 3.12.3.
`T3_K` round-trip gate exited 0 with sha256
`c8ee8a402c8d0cc10a2a9f559a729856266c443ce9e93f40a512a93243889e0e`
(no checked-in expected file in that script).

Bounded by `docs/governance/DETERMINISM_SURFACE_REGISTRY.md`. Compiler
bytecode emission remains Partial in that registry.

## Structural Integrity Status

- `docs/status/STRUCTURAL_INTEGRITY_REPORT.md` reviewed: [ ] yes [x] no
  The path is absent. `docs/records/audits/STRUCTURAL_INTEGRITY_REPORT.md`
  is still dated 2026-02-25 and was not treated as a current pass.
- Required structural checks pass: [ ] yes [x] no
  Dependency firewall exited 0 with 0 waivers, scanning only roots that
  exist (`kernel`, `experimental`, `tools`, `include/t81`). The legacy-path
  script exited 0 while `rg` was failing on missing roots, so that exit is
  not a clean scan. Full `ctest` was not re-run. The scheduled ledger on
  this SHA failed 1 of 442 tests. See the rerun note.

## Required-Context Verification

- Release candidate SHA: `e41e98c0de5bf307e2a64f95d218c1fc847ccd64`
  (main at packet time). The signed tag SHA is not this commit. These
  records land in a later commit. Required-context status for that later
  SHA was not available when this packet was written.
- Required contexts named by `.github/RELEASE_TEMPLATE.md` and by the
  2026-02 packet:
  - [x] `quality gate / required` — `completed` / `success` on the evidence SHA
  - [x] `Analyze (cpp)` — `completed` / `success` on the evidence SHA
- Context verification command executed:
  - `gh api repos/t81dev/t81-foundation/commits/e41e98c0de5bf307e2a64f95d218c1fc847ccd64/check-runs?per_page=100`
  - `gh api repos/t81dev/t81-foundation/branches/main/protection` returned
    HTTP 403 `Resource not accessible by integration`. The required-context
    list was not re-read from branch protection. The two names above are the
    template's names, confirmed only as check-run conclusions.
- Result:
  - [ ] all required contexts completed + successful
  - [ ] one or more required contexts not successful
  Both boxes stay unchecked: protection could not be read, and the tag SHA
  does not exist yet. On the evidence SHA the two named contexts succeeded.
  Full tally: 42 success, 1 failure (`ledger / reproducibility dashboard`),
  4 skipped, 1 cancelled (`determinism / macos-arm64`).

## Release Decision Gate

- Decision: [ ] GO [ ] HOLD
- Approver:
- [ ] PENDING: t81dev sign-off
- Decision timestamp (UTC):
- Blocking reasons (if HOLD):

This packet does not select GO or HOLD. Unsigned items a later stamp has
to cover: the code-freeze box, this decision box, the signed tag, the
branch-protection list (API 403), and a disposition of the scheduled ledger
failure. The ledger failure is not waived in
[INCIDENT_AND_FREEZE_EXCEPTION_CHECK.md](INCIDENT_AND_FREEZE_EXCEPTION_CHECK.md).

## Experimental Changes Summary

- Experimental modules touched: [ ] none [x] yes (list below)
- Notes:
  - `experimental/` has zero files in `v2.3.0..e41e98c0`.
  - Classified experimental under the ambiguity default, because they are
    not registry-Verified rows:
    `fs/canonfs_interchange_ops.cpp` (draft RFC-00D1 import errors),
    `tools/cli/ai/ai_cli_shared.cpp` (`source_sha3_512` on classify-fixed
    provenance), the `2.3.1` wheel packaging of `t81.examples.stranger_proof`,
    `examples/agent-handoff/`, `benchmarks/h07_wasmtime_opa/`, and
    `docs/rfcs/RFC-00D4-agent-receipt-handoff.md`.
  - Holds are untouched by this packet: `SCG-08` Gate 2 stays NO-GO,
    `F01` M1–M6 stay STOP, `H01` / 10A stays BLOCKED, `AXION-AI-001`
    HD01–HD06 stay open, `T81-AIOPT-001` M2 stays EXECUTION_BLOCKED.

## Surface Boundary Classification

- DCP-certified surfaces touched (list):
  VM Interpreter Execution (`vm/vm.cpp`, `vm/policy_trace_bridge.cpp`,
  `#907` performance path). Public C++ version macros only
  (`include/t81/config.hpp`, lock digest updated, semver check passed).
  TISC ISA spec not in the diff.
- Governed non-DCP surfaces touched (list):
  none classified in this packet.
- Experimental surfaces touched (list):
  CanonFS import denial/symlink classification; AI CLI provenance
  `source_sha3_512`; stranger-proof wheel contents; agent-handoff example;
  H07 benchmark records; RFC-00D4 handoff profile under `docs/rfcs/`.
- Classification validated against:
  - `docs/governance/DETERMINISM_SURFACE_REGISTRY.md` [x] yes [ ] no
  - `docs/status/GOVERNED_AGI_PROMOTION_PIPELINE.md` [ ] yes [x] no
    Path absent. Historical copy under `docs/records/status-history/` was
    not used as a current promotion gate.

## Governance scripts (all exit 0 on the evidence SHA)

`check_public_api_semver.py`, `check_root_structure.py` (57 entries),
`check_readme_naming.py`, translation metadata / staleness / semantic
alignment, `check_docs_structure.py`, `check_active_docs_link_hygiene.py`,
`check_license_policy.py`, `check_repo_artifact_hygiene.py`,
`check_spec_code_alignment_baseline.py`, stdlib surface and promotion
snapshot, `check_status_label_coherence.py`, `check_cognitive_tier_boundary.py`,
`check_overclaim_guardrails.py`, `check_docs_governance_hygiene.py`,
`check_determinism_claims.py`, `check_architecture_coherence.py`.

`audit_workflow_actions.py --max-tagged 0 --max-unknown 0` printed
`total=120 pinned_sha=120 tagged=0 unknown=0`.
`audit_workflow_permissions.py --max-missing 0` printed
`total=24 explicit=24 missing=0 write_scoped=8`.

`check_rfc_lifecycle_hygiene.py` exited 0 and printed warnings: RFC-0055 has
two markdown files, RFC-0056 has two markdown files. `114` RFC entries, `7`
numbered ADR files, no duplicate ADR numbers.

`check_tisc_freeze_integrity.py` exited 0 with the `TISC v1.1.0` banner and
`209` opcodes. Spec file not edited.

## Tag

Not created. The Project Lead tag, after the unsigned boxes are checked and
the commit to tag is chosen:

```
git tag -s v2.3.1 <sha> -m 'T81 Foundation v2.3.1'
git tag -v v2.3.1
git push origin v2.3.1
```

- [ ] PENDING: t81dev sign-off

Pushing that tag matches `v*.*.*` and starts:

- `.github/workflows/release.yml` — platform archives, `SHA256SUMS`, SBOM,
  and `softprops/action-gh-release` when the event is a `v*` tag push.
- `.github/workflows/python-wheels.yml` — `publish` runs only for that tag
  push and publishes to PyPI (`environment: pypi`, OIDC).
- `.github/workflows/docker.yml` — pushes `ghcr.io/t81dev/t81-foundation`
  when the event is a `v*` tag push.
- `.github/workflows/inference-bench.yml` — runs `BM_InferenceComparison`
  on a `v*` tag push and opens or updates a PR with the comparison notes.

## Cross-References

- `docs/product/RELEASE_DISCIPLINE.md`
- `docs/product/DETERMINISTIC_CORE_PROFILE.md`
- `docs/governance/FREEZE_ENFORCEMENT.md`
- `docs/governance/DETERMINISM_SURFACE_REGISTRY.md`
- `docs/releases/v2.3.1.md`
