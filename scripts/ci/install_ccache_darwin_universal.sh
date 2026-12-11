#!/usr/bin/env bash
# Install the official ccache Darwin universal binary.
#
# Homebrew stopped publishing Intel x86_64 bottles in September 2026.
# On current macos-15-intel images, `brew install ccache` therefore builds
# ccache 4.14.4 and its build dependencies (cmake, LLVM, Rust, Python, z3,
# and others) from source and exceeds the build job timeout. The upstream
# release archive is a universal Mach-O binary and does not need that tree.
#
# The install directory is ${RUNNER_TEMP}/ccache-darwin, or /tmp/ccache-darwin
# when RUNNER_TEMP is unset. The caller adds that directory to PATH.
set -euo pipefail

version="4.14.4"
expected_sha256="de1429cbcd37d761c5b01153aa99f6f7df7b9a6796d0bd6661bea72782954c72"
url="https://github.com/ccache/ccache/releases/download/v4.14.4/ccache-4.14.4-darwin.tar.gz"
dest="${RUNNER_TEMP:-/tmp}/ccache-darwin"

archive="$(mktemp)"
trap 'rm -f "$archive"' EXIT
curl -fsSL "$url" -o "$archive"

actual_sha256="$(openssl dgst -sha256 "$archive" | awk '{print $NF}')"
if [[ "$actual_sha256" != "$expected_sha256" ]]; then
  echo "ccache ${version} archive sha256 mismatch" >&2
  echo "  expected ${expected_sha256}" >&2
  echo "  actual   ${actual_sha256}" >&2
  exit 1
fi

rm -rf "$dest"
mkdir -p "$dest"
tar -xzf "$archive" -C "$dest" --strip-components=1
chmod +x "$dest/ccache"
if [[ ! -x "$dest/ccache" ]]; then
  echo "ccache binary missing after extract: $dest/ccache" >&2
  exit 1
fi

if [[ "$(uname -s)" == "Darwin" ]]; then
  "$dest/ccache" --version
fi

echo "installed ccache ${version} at $dest/ccache"
