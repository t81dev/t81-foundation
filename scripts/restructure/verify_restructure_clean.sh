#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$repo_root"

# Legacy path patterns that should not appear in active files.
patterns=(
  'src/data_types'
  'src/core'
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
  '`/policy/'
)

# Historical, research, and pinned-baseline artifacts intentionally preserve
# pre-restructure paths.
exclude_globs=(
  '!docs/book/**'
  '!docs/research/**'
  '!docs/architecture/diagnostics/**'
  '!docs/architecture/visualization/**'
  '!docs/ai-context/history/**'
  '!docs/ai-context/SYSTEM_ARCHITECTURE.md'
  '!docs/status/reports/**'
  '!docs/process/proposals/**'
  '!**/archive/**'
  '!build/**'
  '!.git/**'
  '!scripts/ci/check_architecture_coherence.py'
  '!scripts/ci/generate_architecture_visualization.py'
  '!scripts/restructure/phase1_scan.sh'
  '!scripts/restructure/verify_restructure_clean.sh'
  '!scripts/architecture/check_legacy_paths.sh'
  '!docs/governance/MIGRATION_MAP.md'
  '!tests/cpp/mcp_jsonrpc_fuzz_smoke_test.cpp'
)

search_roots=(README*.md docs scripts cli examples include runtime sdk tests spec)

for root in "${search_roots[@]}"; do
  if [[ ! -e "$root" ]]; then
    echo "[error] missing search root: $root"
    exit 2
  fi
done

status=0

for pattern in "${patterns[@]}"; do
  echo "[check] pattern: $pattern"
  rg_args=()
  for glob in "${exclude_globs[@]}"; do
    rg_args+=(--glob "$glob")
  done
  rc=0
  # Anchor at a path boundary so current paths such as runtime/src/vm pass.
  rg -n "(^|[^A-Za-z0-9_/.-])$pattern" "${search_roots[@]}" "${rg_args[@]}" || rc=$?
  case $rc in
    0)
      echo "[fail] legacy path references found for pattern: $pattern"
      status=1
      ;;
    1) echo "[ok] no matches" ;;
    *)
      echo "[error] rg exited with status $rc"
      exit 2
      ;;
  esac
  echo
 done

if [[ $status -ne 0 ]]; then
  echo "restructure verification: FAILED"
  exit 1
fi

echo "restructure verification: PASSED"
