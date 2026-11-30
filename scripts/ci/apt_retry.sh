#!/usr/bin/env bash
# Retry apt-get install when an Ubuntu mirror drops the connection.
# A package error that persists for the whole attempt budget still fails.
set -uo pipefail

attempts="${APT_RETRY_ATTEMPTS:-3}"
delay="${APT_RETRY_DELAY_SECONDS:-15}"

if [[ "$#" -lt 1 ]]; then
  echo "usage: apt_retry.sh [apt-get install arguments...]" >&2
  exit 2
fi

for ((attempt = 1; attempt <= attempts; attempt++)); do
  if sudo apt-get update -qq && sudo apt-get install "$@"; then
    exit 0
  else
    # A failed if has status 0 unless the failing command's status is read here.
    status=$?
  fi
  if ((attempt == attempts)); then
    echo "apt install failed after ${attempts} attempts (status ${status})" >&2
    exit "${status}"
  fi
  echo "apt install failed (attempt ${attempt}/${attempts}, status ${status}); retrying" >&2
  sleep $((attempt * delay))
done
