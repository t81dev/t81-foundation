#!/usr/bin/env python3
"""Portable stand-ins for parted and timeout used by the QEMU boot demos."""

import signal
import struct
import subprocess
import sys
import uuid
import zlib

SECTOR = 512
ESP_TYPE = uuid.UUID("C12A7328-F81F-11D2-BA4B-00A0C93EC93B")


def write_gpt(path):
    """Write a GPT with one EFI system partition from 1 MiB to 63 MiB."""
    with open(path, "r+b") as image:
        image.seek(0, 2)
        sectors = image.tell() // SECTOR
        last = sectors - 1
        first_usable, last_usable = 34, last - 33
        start, end = 2048, 63 * 2048 - 1
        if end > last_usable:
            raise SystemExit("boot image is too small for the EFI partition")

        mbr = bytearray(SECTOR)
        struct.pack_into("<B3sB3sII", mbr, 446, 0, b"\x00\x02\x00", 0xEE,
                         b"\xff\xff\xff", 1, min(last, 0xFFFFFFFF))
        mbr[510:512] = b"\x55\xaa"

        name = "EFI".encode("utf-16-le").ljust(72, b"\0")
        entry = struct.pack("<16s16sQQQ72s", ESP_TYPE.bytes_le, uuid.uuid4().bytes_le,
                            start, end, 0, name)
        entries = entry.ljust(128 * 128, b"\0")
        disk_guid = uuid.uuid4().bytes_le

        def header(current, backup, table_lba):
            raw = bytearray(struct.pack(
                "<8sIIIIQQQQ16sQIII", b"EFI PART", 0x00010000, 92, 0, 0, current, backup,
                first_usable, last_usable, disk_guid, table_lba, 128, 128,
                zlib.crc32(entries)))
            struct.pack_into("<I", raw, 16, zlib.crc32(raw))
            return bytes(raw).ljust(SECTOR, b"\0")

        for lba, data in ((0, mbr), (1, header(1, last, 2)), (2, entries),
                          (last - 32, entries), (last, header(last, 1, last - 32))):
            image.seek(lba * SECTOR)
            image.write(data)


def run_bounded(limit, command):
    """Run command in the foreground and exit 124 when it outlives limit."""
    seconds = float(limit.rstrip("s"))
    child = subprocess.Popen(command)
    signal.signal(signal.SIGTERM, lambda *_: child.terminate())
    try:
        status = child.wait(timeout=seconds)
    except subprocess.TimeoutExpired:
        child.terminate()
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
        return 124
    except KeyboardInterrupt:
        child.terminate()
        child.wait()
        return 130
    return status if status >= 0 else 128 - status


def main(argv):
    if len(argv) == 3 and argv[1] == "gpt":
        write_gpt(argv[2])
        return 0
    if len(argv) >= 4 and argv[1] == "timeout":
        return run_bounded(argv[2], argv[3:])
    print("usage: boot_demo_fallback.py gpt IMAGE | timeout SECONDS COMMAND...",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
