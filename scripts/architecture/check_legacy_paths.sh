#!/usr/bin/env bash
# Scan active source includes for paths removed by the repository restructure.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$repo_root"

# src/* still contains build assembly and some source, so match only retired
# include prefixes. Historical research and migration records live elsewhere.
pattern='^[[:space:]]*#[[:space:]]*include[[:space:]]*[<"]([.][.]/)*(include/t81/core|t81/core|core/(types|isa|vm)|runtime/(jit|tracing)|src/(data_types|tisc|frontend|cli|hash|jit|trace|tiers|hanoi|cog|canonfs))(/|[">])'
roots=(codec crypto drivers experimental ffi fs include inference isa kernel lang src ternaryos tools vm)

if rg --no-config --no-ignore-vcs -n --glob '*.{c,h,cc,hh,cpp,hpp,cxx,hxx,inc,ipp}' "$pattern" "${roots[@]}"; then
  echo "legacy path scan: FAILED (deprecated include)" >&2
  exit 1
else
  scan_status=$?
  if [[ $scan_status -ne 1 ]]; then
    echo "legacy path scan: ERROR (rg exit $scan_status)" >&2
    exit "$scan_status"
  fi
fi

echo "legacy path scan: PASSED"
