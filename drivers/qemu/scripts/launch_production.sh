#!/usr/bin/env bash
# Production launch script for local deployment

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/launch_config.sh"

exec "$QEMU_BIN" -machine virt -snapshot \
    -bios "$BIOS" \
    -drive file="$QEMU_IMG",format=raw,if=none,id=hd0 \
    -device virtio-blk-device,drive=hd0 \
    -nographic -serial null -monitor none \
    -m 256M -smp 2
