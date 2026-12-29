#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$repo_root"

patterns=(
  'src/data_types'
  'include/t81/core'
  'src/tisc'
  'src/vm'
  'src/axion'
  'src/lang'
  'src/frontend'
  'src/cli'
  'src/tools'
  'src/hash'
  'src/jit'
  'src/trace'
  'src/tiers'
  'src/hanoi'
  'src/cog'
)

# Historical, research, and pinned-baseline artifacts intentionally preserve
# pre-restructure paths. git grep is used so the scan needs no extra tools.
excludes=(
  ':(exclude)docs/book'
  ':(exclude)docs/research'
  ':(exclude)docs/architecture/diagnostics'
  ':(exclude)docs/architecture/visualization/history'
  ':(exclude)docs/ai-context/history'
  ':(exclude)docs/ai-context/SYSTEM_ARCHITECTURE.md'
  ':(exclude)docs/status/reports'
  ':(exclude)docs/process/proposals'
  ':(exclude,glob)**/archive/**'
  ':(exclude)scripts/ci/check_architecture_coherence.py'
  ':(exclude)scripts/ci/generate_architecture_visualization.py'
  ':(exclude)scripts/architecture/refresh_architecture_visualization.py'
  ':(exclude)scripts/restructure/phase1_scan.sh'
  ':(exclude)scripts/restructure/verify_restructure_clean.sh'
  ':(exclude)scripts/architecture/check_legacy_paths.sh'
  ':(exclude)tests/cpp/mcp_jsonrpc_fuzz_smoke_test.cpp'
)

search_roots=(README*.md docs scripts cli examples include runtime sdk tests spec)

for root in "${search_roots[@]}"; do
  if [[ ! -e "$root" ]]; then
    echo "[error] missing search root: $root"
    exit 2
  fi
done

status=0
for p in "${patterns[@]}"; do
  echo "[check] $p"
  rc=0
  # Anchor at a path boundary so current paths such as runtime/src/vm pass.
  git grep --untracked -n -I -E "(^|[^A-Za-z0-9_/.-])$p" -- "${search_roots[@]}" "${excludes[@]}" || rc=$?
  case $rc in
    0)
      echo "[fail] deprecated path pattern found: $p"
      status=1
      ;;
    1) echo "[ok] no matches" ;;
    *)
      echo "[error] git grep exited with status $rc"
      exit 2
      ;;
  esac
  echo
 done

if [[ $status -ne 0 ]]; then
  echo "legacy path scan: FAILED"
  exit 1
fi

echo "legacy path scan: PASSED"
