#!/usr/bin/env python3
"""Apply T81 CI optimizations to .github/workflows/ci.yml (idempotent).

Optimizations:
  1. concurrency cancel-in-progress for PRs
  2. stable content-hash ccache keys
  3. changes job (dorny/paths-filter)
  4. gate sanitizers, fuzzing, benchmarks on heavy path changes for PRs

Usage:
  python3 scripts/ci/apply_ci_optimizations.py [.github/workflows/ci.yml]
"""
from pathlib import Path
import sys

path = Path(sys.argv[1] if len(sys.argv) > 1 else ".github/workflows/ci.yml")
text = path.read_text()
orig = text

# 1. Concurrency
if "cancel-in-progress:" not in text:
    old = """permissions:
  contents: read
  actions: read
  checks: read

jobs:"""
    new = """permissions:
  contents: read
  actions: read
  checks: read

# Cancel superseded runs on the same ref (PRs and feature branches).
# Nightly schedule and workflow_dispatch keep independent groups.
concurrency:
  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

jobs:"""
    if old not in text:
        sys.exit("permissions block not found")
    text = text.replace(old, new, 1)
    print("+ concurrency")

# 2. ccache key
old_cc = "key: ccache-${{ runner.os }}-${{ matrix.compiler }}-${{ github.ref }}"
new_cc = (
    "key: ccache-${{ runner.os }}-${{ matrix.compiler }}-"
    "${{ hashFiles('CMakeLists.txt', 'cmake/**', 'include/**', 'src/**', 'vm/**', 'core/**', 'isa/**') }}"
)
if old_cc in text:
    text = text.replace(old_cc, new_cc, 1)
    print("+ stable ccache key")
elif "hashFiles('CMakeLists.txt'" in text:
    print("= ccache key already optimized")
else:
    print("! ccache key pattern not found")

# 3. changes job
if 'name: " detect / changed paths "' not in text:
    marker = """jobs:
  ############################################################################
  # JOB: spec-and-docs
  ############################################################################
  spec-and-docs:"""
    changes = """jobs:
  ############################################################################
  # JOB: changes — path filter for selective heavy lanes
  ############################################################################
  changes:
    name: " detect / changed paths "
    runs-on: ubuntu-latest
    timeout-minutes: 5
    outputs:
      code: ${{ steps.filter.outputs.code }}
      heavy: ${{ steps.filter.outputs.heavy }}
    steps:
      - name: Checkout repository
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v6
        with:
          fetch-depth: 0
      - name: Detect changed paths
        id: filter
        uses: dorny/paths-filter@de90cc6fb38fc0963ad72b210f1f284cd68cea36 # v3.0.2
        with:
          filters: |
            code:
              - 'src/**'
              - 'include/**'
              - 'vm/**'
              - 'core/**'
              - 'isa/**'
              - 'kernel/**'
              - 'fs/**'
              - 'crypto/**'
              - 'lang/**'
              - 'ffi/**'
              - 'runtime/**'
              - 'ternaryos/**'
              - 'experimental/**'
              - 'tests/**'
              - 'CMakeLists.txt'
              - 'cmake/**'
              - 'CMakePresets.json'
              - 'tools/**'
              - 'scripts/ci/**'
              - '.github/workflows/ci.yml'
            heavy:
              - 'src/**'
              - 'include/**'
              - 'vm/**'
              - 'core/**'
              - 'isa/**'
              - 'kernel/**'
              - 'tests/**'
              - 'CMakeLists.txt'
              - 'cmake/**'
              - 'benchmarks/**'
              - 'fuzz/**'
              - '.github/workflows/ci.yml'

  ############################################################################
  # JOB: spec-and-docs
  ############################################################################
  spec-and-docs:"""
    if marker not in text:
        sys.exit("spec-and-docs marker not found")
    text = text.replace(marker, changes, 1)
    print("+ changes job")

# 4. Gate heavy jobs
def gate(job_key: str, name_line: str) -> bool:
    global text
    old = f"""  {job_key}:
    name: "{name_line}"
    needs: spec-and-docs"""
    new = f"""  {job_key}:
    name: "{name_line}"
    if: >
      github.event_name != 'pull_request' ||
      needs.changes.outputs.heavy == 'true'
    needs: [spec-and-docs, changes]"""
    if old in text:
        text = text.replace(old, new, 1)
        print(f"+ gated {job_key}")
        return True
    print(f"! could not gate {job_key}")
    return False

gate("sanitizers", " build / sanitizers ")
gate("fuzzing", " fuzzing / frontend ")
gate("benchmarks", " benchmark / linux-x86_64 ")

if text == orig:
    print("No changes needed")
else:
    path.write_text(text)
    print(f"Wrote {path} ({len(text.splitlines())} lines)")
