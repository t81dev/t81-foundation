#!/usr/bin/env bash
# Retry apt-get install when an Ubuntu mirror drops the connection.
# A package error that persists for the whole attempt budget still fails.
#
# GitHub-hosted Ubuntu 26.04 image 20261207.23.1 can boot on AWS with
# /etc/apt/sources.list.d/ubuntu.sources truncated to 0 bytes
# (actions/runner-images#15501). apt-get update then exits 0 after indexing
# only packages.microsoft.com, so Ubuntu archive packages have no
# installation candidate. Repeating the update leaves the empty file in
# place. Restore a concrete deb822 source before the first update.
set -uo pipefail

attempts="${APT_RETRY_ATTEMPTS:-3}"
delay="${APT_RETRY_DELAY_SECONDS:-15}"

if [[ "$#" -lt 1 ]]; then
  echo "usage: apt_retry.sh [apt-get install arguments...]" >&2
  exit 2
fi

# APT_UBUNTU_SOURCES* and APT_OS_RELEASE / APT_MIRROR_LIST override the host
# paths so tests can exercise the empty-file repair without touching the machine.
ubuntu_sources="${APT_UBUNTU_SOURCES:-/etc/apt/sources.list.d/ubuntu.sources}"
ubuntu_sources_template="${APT_UBUNTU_SOURCES_TEMPLATE:-/etc/cloud/templates/sources.list.ubuntu.deb822.tmpl}"
apt_mirror_list="${APT_MIRROR_LIST:-/etc/apt/apt-mirrors.txt}"
apt_os_release="${APT_OS_RELEASE:-/etc/os-release}"

has_active_deb_entry() {
  local file="$1"
  [[ -f "$file" ]] && grep -Eq '^[[:space:]]*Types:[[:space:]]+deb([[:space:]]|$)' "$file"
}

template_is_concrete() {
  local file="$1"
  [[ -s "$file" ]] || return 1
  has_active_deb_entry "$file" || return 1
  grep -Eq '^[[:space:]]*URIs:[[:space:]]+(https?://|mirror\+file:)' "$file" || return 1
  ! grep -q '{{' "$file"
}

restore_ubuntu_sources_if_empty() {
  # Ubuntu 22.04 keeps its archive in sources.list and has no ubuntu.sources.
  [[ -e "$ubuntu_sources" ]] || return 0
  if has_active_deb_entry "$ubuntu_sources"; then
    return 0
  fi

  if template_is_concrete "$ubuntu_sources_template"; then
    echo "ubuntu.sources has no active deb entry; restoring it from ${ubuntu_sources_template}" >&2
    if sudo cp "$ubuntu_sources_template" "$ubuntu_sources"; then
      sudo chmod 644 "$ubuntu_sources" || true
      return 0
    fi
    echo "failed to restore ${ubuntu_sources} from ${ubuntu_sources_template}" >&2
  fi

  local codename=""
  if [[ -r "$apt_os_release" ]]; then
    codename="$(
      # shellcheck disable=SC1090
      . "$apt_os_release"
      printf '%s' "${VERSION_CODENAME:-}"
    )"
  fi
  if [[ ! "$codename" =~ ^[a-z][a-z0-9]*$ ]]; then
    echo "ubuntu.sources has no active deb entry and no Ubuntu codename is available" >&2
    return 0
  fi

  local archive_uri="http://archive.ubuntu.com/ubuntu/"
  local security_uri="http://security.ubuntu.com/ubuntu/"
  if [[ -s "$apt_mirror_list" ]] && grep -Eq '^https?://' "$apt_mirror_list"; then
    archive_uri="mirror+file:${apt_mirror_list}"
    security_uri="$archive_uri"
  fi
  local keyring="/usr/share/keyrings/ubuntu-archive-keyring.gpg"
  echo "ubuntu.sources has no active deb entry; writing a ${codename} archive source" >&2
  sudo tee "$ubuntu_sources" >/dev/null <<EOF
Types: deb
URIs: ${archive_uri}
Suites: ${codename} ${codename}-updates ${codename}-backports
Components: main universe restricted multiverse
Signed-By: ${keyring}

Types: deb
URIs: ${security_uri}
Suites: ${codename}-security
Components: main universe restricted multiverse
Signed-By: ${keyring}
EOF
  sudo chmod 644 "$ubuntu_sources" || true
}

restore_ubuntu_sources_if_empty

# GitHub-hosted Ubuntu images ship a packages.microsoft.com source. When that
# feed answers 403 or its signature is rejected, apt-get update fails even
# though the Ubuntu archive is fine. Drop that source and update once more.
apt_sources_dir="${APT_SOURCES_LIST_D:-/etc/apt/sources.list.d}"

drop_microsoft_prod_sources() {
  local removed=0
  local file
  [[ -d "$apt_sources_dir" ]] || return 1
  shopt -s nullglob
  for file in "$apt_sources_dir"/*; do
    if [[ -f "$file" ]] && grep -q 'packages.microsoft.com' "$file"; then
      echo "removing apt source that references packages.microsoft.com: ${file}" >&2
      sudo rm -f -- "$file"
      removed=1
    fi
  done
  shopt -u nullglob
  (( removed == 1 ))
}

apt_update() {
  if sudo apt-get update -qq; then
    return 0
  fi
  local status=$?
  if drop_microsoft_prod_sources && sudo apt-get update -qq; then
    return 0
  fi
  return "$status"
}

for ((attempt = 1; attempt <= attempts; attempt++)); do
  if apt_update && sudo apt-get install "$@"; then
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
