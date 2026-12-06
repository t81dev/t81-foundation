#!/usr/bin/env python3
"""Verify canonical release-version and hold-status alignment across core docs.

Prevents post-release status drift between:
- ``pyproject.toml`` (SDK version)
- ``PUBLIC_API_LOCK.json`` (locked API version)
- ``AGENTS.md`` (agent entry rules)
- ``docs/ROADMAP.md`` (contributor roadmap)
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys


STALE_PHRASES: tuple[str, ...] = (
    "v2.3.1 tag is unpushed",
    "v2.3.1 tag unpushed",
    "v2.3.1` tag remains unpushed",
    "PyPI still serves `t81==2.3.0`",
    "SCG-08` Gate 2 remains withheld",
    "Gate 2 empirical benchmarking remains **strictly withheld**",
)


def extract_pyproject_version(pyproject_text: str) -> str:
    match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject_text, re.MULTILINE)
    if not match:
        raise ValueError("could not locate version = \"...\" in pyproject.toml")
    return match.group(1)


def check_repo(repo_root: Path) -> list[str]:
    errors: list[str] = []

    pyproject_path = repo_root / "pyproject.toml"
    lock_path = repo_root / "docs" / "governance" / "PUBLIC_API_LOCK.json"
    agents_path = repo_root / "AGENTS.md"
    roadmap_path = repo_root / "docs" / "ROADMAP.md"

    py_ver = extract_pyproject_version(pyproject_path.read_text(encoding="utf-8"))
    lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
    lock_ver = str(lock_data.get("version", ""))

    if not lock_ver:
        errors.append("PUBLIC_API_LOCK.json is missing top-level 'version'")
    elif lock_ver != py_ver:
        errors.append(
            f"version mismatch: pyproject.toml={py_ver!r} vs PUBLIC_API_LOCK.json={lock_ver!r}"
        )

    agents_text = agents_path.read_text(encoding="utf-8")
    if f"t81=={py_ver}" not in agents_text:
        errors.append(f"AGENTS.md does not reference current SDK version t81=={py_ver}")

    roadmap_text = roadmap_path.read_text(encoding="utf-8")
    if py_ver not in roadmap_text:
        errors.append(f"docs/ROADMAP.md does not reference current version {py_ver}")

    for rel, text in (("AGENTS.md", agents_text), ("docs/ROADMAP.md", roadmap_text)):
        for phrase in STALE_PHRASES:
            if phrase in text:
                errors.append(f"{rel} contains stale status phrase: {phrase!r}")

    return errors


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    errors = check_repo(repo_root)
    if errors:
        for err in errors:
            print(f"[STATUS SYNC ERROR] {err}", file=sys.stderr)
        return 1
    print("status anchor sync: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
