#!/usr/bin/env bash
# Production monitoring script for local deployment

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/launch_config.sh"
MONITOR_PORT="${MONITOR_PORT:-1234}"

exec "$QEMU_BIN" -machine virt -snapshot \
    -bios "$BIOS" \
    -drive file="$QEMU_IMG",format=raw,if=none,id=hd0 \
    -device virtio-blk-device,drive=hd0 \
    -nographic -serial null \
    -monitor "telnet:localhost:${MONITOR_PORT},server,nowait"
