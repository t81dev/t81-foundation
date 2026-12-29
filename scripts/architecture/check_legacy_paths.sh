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
# pre-restructure paths.
globs=(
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
  '!tests/cpp/mcp_jsonrpc_fuzz_smoke_test.cpp'
)

search_roots=(README*.md docs scripts cli examples include runtime sdk tests spec)

for root in "${search_roots[@]}"; do
  if [[ ! -e "$root" ]]; then
    echo "[error] missing search root: $root"
    exit 2
  fi
done

rg_args=()
for glob in "${globs[@]}"; do
  rg_args+=(--glob "$glob")
done

status=0
for p in "${patterns[@]}"; do
  echo "[check] $p"
  rc=0
  # Anchor at a path boundary so current paths such as runtime/src/vm pass.
  rg -n "(^|[^A-Za-z0-9_/.-])$p" "${search_roots[@]}" "${rg_args[@]}" || rc=$?
  case $rc in
    0)
      echo "[fail] deprecated path pattern found: $p"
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
  echo "legacy path scan: FAILED"
  exit 1
fi

echo "legacy path scan: PASSED"
