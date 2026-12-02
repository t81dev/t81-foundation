#!/usr/bin/env bash
# Compatibility entry point for the architecture legacy-include check.
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec bash "$script_dir/../architecture/check_legacy_paths.sh" "$@"
