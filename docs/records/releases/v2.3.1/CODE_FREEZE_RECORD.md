# Code-freeze record for v2.3.1

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Code-freeze record for v2.3.1](#code-freeze-record-for-v231)
  - [What was on main](#what-was-on-main)
  - [Scope that would be frozen](#scope-that-would-be-frozen)
  - [Declaration](#declaration)

<!-- T81-TOC:END -->


Status: Record prepared. Freeze is not declared.
Evidence base: `e41e98c0de5bf307e2a64f95d218c1fc847ccd64`
Observed: 2026-11-30T19:26:37Z
Process: `docs/process/roadmaps-plans/RELEASING.md` step 1 ("Freeze: Code freeze on `main`")

This file is the missing code-freeze record for `2.3.1`. It does not freeze
`main`. A freeze exists only after the Project Lead checks the box below.

## What was on main

`origin/main` and `HEAD` were `e41e98c0de5bf307e2a64f95d218c1fc847ccd64`
(`Align freeze pins, RFC/ADR indexes, and live status pointers (#917)`,
2026-11-30 12:16:28 -0500).

Version pins read from that commit:

| Source | Value |
| :--- | :--- |
| `pyproject.toml` `version` | `2.3.1` |
| `docs/governance/PUBLIC_API_LOCK.json` `version` | `2.3.1` |
| `include/t81/config.hpp` | `T81_VERSION_MAJOR 2`, `MINOR 3`, `PATCH 1`, `T81_VERSION_STR "2.3.1"` |
| Built `t81 --version` | `T81 Foundation 2.3.1` |
| Git tag `v2.3.1` | absent (`git tag -l v2.3.1` printed nothing) |
| Previous tag | `v2.3.0` at `be816e2123dc2a22ee31339eb6b5f27a1bc60c8b` |

`python3 scripts/governance/check_public_api_semver.py` exited 0:

```
public API semver lock check PASSED
- version: 2.3.1
- digest: 3258c72a23445b7d80729d8e2e3cf9b50e3ab6812fb050a12f936284fd9aa888
```

The digest differs from the `v2.3.0` lock digest
`9b3eb99da05784c892d311651e356e4c3313a48cc7ea2a30df909fb7819e3514` because
`include/t81/config.hpp` is inside `include/t81/**/*.hpp`. The only edit to
that header from `v2.3.0` to this SHA is the patch macro and version string
(`0` / `"2.3.0"` to `1` / `"2.3.1"`).

`python3 scripts/ci/check_tisc_freeze_integrity.py` exited 0 and printed:

```
SUCCESS: TISC v1.1.0 Freeze Integrity Verified.
- Count: 209 opcodes
- Bitwise Ops: Verified
- Reserved Range: Clean
```

The checker reads `spec/tisc/opcode-registry.md`. Its banner says `v1.1.0`.
`spec/tisc-spec.md` is not in `git diff --name-only v2.3.0..e41e98c0`. This
record does not edit that spec and does not treat the checker banner as a
change to the `TISC v1.9.0` identifier in `docs/governance/FREEZE_ENFORCEMENT.md`.

## Scope that would be frozen

Commits on `main` after `v2.3.0` (`be816e212`) through `e41e98c0`:

- `1a4c0a94` `#905` outsider BitNet-2B proof
- `f1bd541e` `#906` H07 comparison
- `b5cbbc99` `#907` VM trace-reason / JIT reason performance
- `3442044f` `#908` RFC-00D4 handoff profile and tests
- `924ccd5f` `#909` README synthesis
- `67a23c16` `#910` MCP-to-MCP handoff test
- `912e3430` `#911` status reconcile
- `8c49c6b8` `#912` CanonFS import denial and symlink classification
- `bea04fd6` `#914` imported-model identity in the receipt handoff
- `a4df968a` `#913` `2.3.1` packaging
- `433a8d81` `#920` lychee retry
- `e41e98c0` `#917` freeze-pin and index docs

81 files, `+5280 / -178` by `git diff --stat`. No file under `experimental/`
and no edit to `spec/tisc-spec.md`.

These release records are docs added after `e41e98c0`. They do not change
runtime behavior. The signed tag, if the Project Lead creates one, is a
later SHA.

## Declaration

- [ ] PENDING: t81dev sign-off

Checking that box is the code-freeze declaration for `v2.3.1`. Until it is
checked, `main` is not frozen by this record, and no tag is authorized.
