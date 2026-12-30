#!/bin/zsh
set -euo pipefail

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"

# run_qemu_slice6_shell.sh
#
# Builds the current QEMU AArch64 disk image from the current build tree and
# boots it interactively, attaching the serial console to stdio so the user can
# work directly at the Axion serial shell (`t81sh`) prompt.
#
# Usage:
#   run_qemu_slice6_shell.sh <build-dir> [canon-store-img] [options]
#
# <build-dir>        CMake build directory containing BOOTAA64.EFI.
# [canon-store-img]  Optional raw CanonFS image to attach as the second
#                    virtio-mmio block device.
#
# Environment overrides:
#   T81_QEMU_BIN        Path to qemu-system-aarch64
#   T81_EDK2_CODE       Path to edk2-aarch64-code.fd
#   T81_EDK2_VARS       Path to edk2-arm-vars.fd template
#   T81_QEMU_ACCEL      Force accelerator: hvf or tcg

usage() {
  print -r -- "Usage: run_qemu_slice6_shell.sh <build-dir> [canon-store-img] [options]

Boots the QEMU AArch64 slice6 guest with its serial shell on stdio.

  --exec CMD        run CMD non-interactively and power off (repeatable)
  --script FILE     run one command per line non-interactively
  --program SPEC    load a program as [name=]path for non-interactive runs
  --policy FILE     .apl policy for non-interactive runs
  --timeout SECS    time limit for non-interactive runs
  --json            print non-interactive results as JSON
  --no-tui          disable the studio/agent TUI handoff
  -h, --help        show this help

Non-interactive runs use 't81 ternaryos guest', which refuses a canon store
that contains native T81X or T81M fixtures."
}

positional=()
batch=()
no_tui=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help) usage; exit 0 ;;
    --no-tui) no_tui=1; shift ;;
    --json) batch+=(--json); shift ;;
    --exec|--script|--program|--policy|--timeout)
      if [[ $# -lt 2 ]]; then
        print -u2 -- "$1 requires a value"
        exit 2
      fi
      batch+=("$1" "$2"); shift 2 ;;
    -*) print -u2 -- "unknown option: $1"; usage >&2; exit 2 ;;
    *) positional+=("$1"); shift ;;
  esac
done

if [[ ${#positional[@]} -lt 1 || ${#positional[@]} -gt 2 ]]; then
  usage >&2
  exit 2
fi

build_dir=${positional[1]}
canon_store=${positional[2]:-}

script_dir=${0:A:h}
repo_root=${script_dir:h:h:h}

find_tool() {
  local found=${commands[$1]:-}
  print -r -- "${found:-/opt/homebrew/bin/$1}"
}
find_firmware() {
  local candidate
  for candidate in "$@"; do
    if [[ -f "$candidate" ]]; then
      print -r -- "$candidate"
      return
    fi
  done
  print -r -- "$1"
}

cmake_bin=${T81_CMAKE_BIN:-$(find_tool cmake)}
python_bin=${T81_PYTHON_BIN:-$(find_tool python3)}

qemu_bin=${T81_QEMU_BIN:-$(find_tool qemu-system-aarch64)}
edk2_code=${T81_EDK2_CODE:-$(find_firmware /opt/homebrew/share/qemu/edk2-aarch64-code.fd \
  /usr/local/share/qemu/edk2-aarch64-code.fd /usr/share/AAVMF/AAVMF_CODE.fd \
  /usr/share/qemu/edk2-aarch64-code.fd)}
edk2_vars_template=${T81_EDK2_VARS:-$(find_firmware /opt/homebrew/share/qemu/edk2-arm-vars.fd \
  /usr/local/share/qemu/edk2-arm-vars.fd /usr/share/AAVMF/AAVMF_VARS.fd \
  /usr/share/qemu/edk2-arm-vars.fd)}
tui_bin=${T81_SHELL_TUI_BIN:-$build_dir/t81_ternaryos_shell_tui}

for path in "$cmake_bin" "$qemu_bin" "$edk2_code" "$edk2_vars_template" "$build_dir"; do
  if [[ ! -e "$path" ]]; then
    echo "missing required path: $path" >&2
    exit 1
  fi
done

if [[ -n "$canon_store" && ! -e "$canon_store" ]]; then
  echo "missing canon store image: $canon_store" >&2
  exit 1
fi

if [[ ${#batch[@]} -gt 0 ]]; then
  "$cmake_bin" --build "$build_dir" --target t81 t81_ternaryos_qemu_slice6_efi >&2
  if [[ -n "$canon_store" ]]; then
    batch+=(--base-store "$canon_store")
  fi
  exec "$build_dir/t81" ternaryos guest \
    --efi "$build_dir/ternaryos/qemu_slice6/BOOTAA64.EFI" \
    --qemu "$qemu_bin" --firmware "$edk2_code" --firmware-vars "$edk2_vars_template" \
    "${batch[@]}"
fi

output_dir="$build_dir/ternaryos/qemu_slice6_shell"
/bin/mkdir -p "$output_dir"

# Always refresh the slice6 EFI first so the interactive shell cannot boot a
# stale BOOTAA64.EFI after shell/backend changes.
"$cmake_bin" --build "$build_dir" --target t81_ternaryos_qemu_slice6_efi

tui_handoff_enabled=0
if [[ "$no_tui" -eq 0 && -x "$python_bin" ]]; then
  if [[ ! -x "$tui_bin" && -z "${T81_SHELL_TUI_BIN:-}" ]]; then
    "$cmake_bin" --build "$build_dir" --target t81_ternaryos_shell_tui >/dev/null 2>&1 || true
  fi
  if [[ -x "$tui_bin" ]]; then
    tui_handoff_enabled=1
  fi
fi

arm_image="$output_dir/qemu_slice6_guest.img"
if [[ -x /usr/bin/hdiutil ]]; then
  /bin/zsh "$script_dir/build_qemu_slice6_artifact.sh" "$build_dir" "$output_dir"
else
  "$cmake_bin" --build "$build_dir" --target t81
  /bin/rm -f "$arm_image"
  "$build_dir/t81" ternaryos image --efi "$build_dir/ternaryos/qemu_slice6/BOOTAA64.EFI" \
    --out "$arm_image"
fi

vars_copy="$output_dir/edk2-aarch64-vars.fd"
/bin/cp "$edk2_vars_template" "$vars_copy"

accel=${T81_QEMU_ACCEL:-}
if [[ -z "$accel" ]]; then
  # Slice6 has been more reliable under TCG than HVF on local developer
  # laptops, especially through the later EL0 scheduler phases and shell handoff.
  # Keep HVF available as an explicit override, but default the launcher to TCG.
  accel=tcg
fi

machine_arg=""
cpu_arg=""
if [[ "$accel" == "hvf" ]]; then
  machine_arg="virt,accel=hvf,gic-version=3"
  cpu_arg="host"
else
  machine_arg="virt,gic-version=3"
  cpu_arg="cortex-a57"
fi

echo "booting Axion serial shell:"
echo "  image: $arm_image"
echo "  vars:  $vars_copy"
if [[ -n "$canon_store" ]]; then
  echo "  canon: $canon_store"
fi
echo "  accel: $accel"
if [[ "$tui_handoff_enabled" -eq 1 ]]; then
  echo "  studio: host-assisted handoff enabled"
else
  echo "  studio: hosted handoff unavailable"
fi
echo "  exit:  Ctrl-a x"

cmd=(
  "$qemu_bin"
  -nodefaults
  -machine "$machine_arg"
  -cpu "$cpu_arg"
  -smp 1
  -m 512
  -nographic
  -monitor none
  -serial stdio
  -global virtio-mmio.force-legacy=off
  -drive "if=pflash,format=raw,readonly=on,file=$edk2_code"
  -drive "if=pflash,format=raw,file=$vars_copy"
  -drive "id=boot0,if=none,format=raw,file=$arm_image"
  -device "virtio-blk-device,drive=boot0,bootindex=0"
)

if [[ -n "$canon_store" ]]; then
  cmd+=(
    -drive "id=canon0,if=none,format=raw,file=$canon_store"
    -device "virtio-blk-device,drive=canon0,bootindex=1"
  )
fi

if [[ "$tui_handoff_enabled" -eq 1 ]]; then
  exec "$python_bin" "$script_dir/qemu_shell_handoff.py" \
    --trigger "[axion studio handoff] hosted-phase5" \
    --trigger "[axion agent handoff] hosted-phase5" \
    --launch "$tui_bin" \
    -- "${cmd[@]}"
fi

exec "${cmd[@]}"
