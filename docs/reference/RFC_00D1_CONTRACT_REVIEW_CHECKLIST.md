# RFC-00D1 Contract Review Checklist

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [RFC-00D1 Contract Review Checklist](#rfc-00d1-contract-review-checklist)
  - [Use This For Changes To](#use-this-for-changes-to)
  - [The Current Build-Against Surfaces Must Stay Aligned](#the-current-build-against-surfaces-must-stay-aligned)
  - [Treat These As Breaking For The v1 Contract](#treat-these-as-breaking-for-the-v1-contract)
  - [Keep These Questions Explicitly Deferred](#keep-these-questions-explicitly-deferred)
  - [Minimal Review Questions](#minimal-review-questions)

<!-- T81-TOC:END -->


Use this checklist when changing the current RFC-00D1 build-against surface.

It is a maintenance checklist for the accepted v1 contract. Use it to preserve
backward compatibility.

## Use This For Changes To

- `canonfs import`
- `canonfs export`
- RFC-00D1 JSON result, provenance, or manifest schemas
- the checked-in CanonFS interchange example
- the frozen `v1/` fixture set
- CLI contract tests covering the v1 interchange contract

## The Current Build-Against Surfaces Must Stay Aligned

Review all of the following together:

1. [RFC-00D1-canonfs-foreign-filesystem-interchange.md](../../spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md)
2. [examples/storage-and-canonfs/canonfs-interchange/README.md](../../examples/storage-and-canonfs/canonfs-interchange/README.md)
3. [examples/storage-and-canonfs/canonfs-interchange/v1/README.md](../../examples/storage-and-canonfs/canonfs-interchange/v1/README.md)
4. frozen `v1/` request and output fixtures in
   `examples/storage-and-canonfs/canonfs-interchange/v1/`
5. [tests/cpp/cli_contract_test.cpp](../../tests/cpp/cli_contract_test.cpp)
6. [tests/cpp/canonfs_interchange_test.cpp](../../tests/cpp/canonfs_interchange_test.cpp)

If one of these changes, check whether the others now drift.

## Treat These As Breaking For The v1 Contract

The current build-against surface should be treated as broken unless the change
is intentionally promoted and documented across all review surfaces above.

Breaking areas include:

- schema ids:
  - `t81.canonfs-import.v1`
  - `t81.canonfs-export.v1`
  - `t81.canonfs-import-provenance.v1`
  - `t81.canonfs-export-provenance.v1`
  - `t81.canonfs-interchange-manifest.v1`
- source or target kinds:
  - `host-file`
  - `host-directory`
- linkage fields:
  - `provenance_schema`
  - `manifest_schema`
- structured error entry field set:
  - `kind`
  - `message`
  - `code`
  - `reason`
- structured error entry order in emitted JSON:
  - `kind`
  - `message`
  - `code`
  - `reason`
- built-in policy-profile names or their narrow admission semantics:
  - `permissive`
  - `import-only`
  - `export-only`
  - `deny-all`

## Keep These Questions Explicitly Deferred

Do not let these become accidentally “settled” through examples or code drift:

- symlink posture
- archive or bundle export
- text output as a co-equal contract
- schema-catalog relocation beyond the RFC-local schema artifacts

If a change touches one of these, narrow the work or update the RFC
intentionally before treating the result as part of the accepted contract.

## Minimal Review Questions

Before merging a change in this lane, answer:

1. Does the RFC still describe the accepted v1 contract accurately?
2. Does the main checked-in example still match the current CLI/core behavior?
3. Does the frozen `v1/` fixture set still match the contract tests?
4. Did any schema id, field name, field order, or policy-profile meaning
   drift?
5. Is this tightening clarity, or widening the surface?

If the answer to 5 is “widening,” it should usually stop and be narrowed first.
