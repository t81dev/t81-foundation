# Common configuration for the local launch and monitoring wrappers.
repo_root="$(cd "$SCRIPT_DIR/../../.." && pwd)"
QEMU_IMG="${QEMU_IMG:-$repo_root/build/qemu_test_debug/qemu_slice6_guest.img}"
QEMU_BIN="${QEMU_BIN:-qemu-system-aarch64}"

if [[ ! -s "$QEMU_IMG" || ! -f "$QEMU_IMG" ]]; then
    echo "QEMU image missing or empty: $QEMU_IMG. Build an image or set QEMU_IMG." >&2
    exit 1
fi

if ! command -v "$QEMU_BIN" >/dev/null 2>&1; then
    echo "QEMU executable unavailable: $QEMU_BIN" >&2
    exit 1
fi

if [[ -n "${BIOS:-}" ]]; then
    firmware_candidates=("$BIOS")
else
    firmware_candidates=(
        /usr/share/AAVMF/AAVMF_CODE.fd
        /usr/share/qemu/edk2-aarch64-code.fd
        /opt/homebrew/share/qemu/edk2-aarch64-code.fd
        /usr/local/share/qemu/edk2-aarch64-code.fd
    )
fi
for candidate in "${firmware_candidates[@]}"; do
    if [[ -f "$candidate" && -s "$candidate" ]]; then
        BIOS="$candidate"
        return
    fi
done
echo "EDK2 AArch64 firmware unavailable; set BIOS." >&2
exit 1
