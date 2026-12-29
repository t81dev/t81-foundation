"""Run the bundled native ``t81`` CLI from ``t81`` or ``python -m t81``."""

from __future__ import annotations

import os
import subprocess
import sys
from typing import Optional, Sequence

from . import cli_path


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        binary = str(cli_path())
    except FileNotFoundError as exc:
        print(f"t81: {exc}", file=sys.stderr)
        return 1
    command = [binary, *args]
    if os.name == "nt":
        try:
            return subprocess.call(command)
        except KeyboardInterrupt:
            return 130
    sys.stdout.flush()
    sys.stderr.flush()
    os.execv(binary, command)
    return 1  # pragma: no cover


if __name__ == "__main__":
    sys.exit(main())
