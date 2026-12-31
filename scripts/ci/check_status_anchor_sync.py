#!/usr/bin/env python3
"""Verify canonical release-version and hold-status alignment across core docs.

Prevents post-release status drift between:
- ``pyproject.toml`` (SDK version)
- ``PUBLIC_API_LOCK.json`` (locked API version)
- ``AGENTS.md`` (agent entry rules)
- ``docs/ROADMAP.md`` (contributor roadmap)
- ``SUBSTRATE_CONTRACTS.json`` (substrate version)
- contributor, governance, status, architecture, and SDK entry docs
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

# Docs that must mention the current release version.
VERSIONED_DOCS: tuple[str, ...] = (
    "README.md",
    "index.html",
    ".cursorrules",
    "PROJECT_STRUCTURE.md",
    "CONTRIBUTING.md",
    "docs/HANDOFF.md",
    "docs/BUILDABLE_NEXT_STEPS.md",
    "docs/PROJECT_BOUNDARIES.md",
    "docs/reference/STATUS.md",
    "docs/reference/VERSIONING.md",
    "docs/reference/CHANGELOG.md",
    "docs/governance/FREEZE_ENFORCEMENT.md",
    "docs/governance/README.md",
    "docs/status/IMPLEMENTATION_MATRIX.md",
    "docs/status/PROJECT_CONTROL_CENTER.md",
    "docs/status/SYSTEM_STATUS.md",
    "docs/architecture/OVERVIEW.md",
    "docs/architecture/T81_ARCHITECTURE_REPORT.md",
    "docs/architecture/OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md",
    "docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md",
    "docs/architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md",
    "docs/explanation/ARCHITECTURE.md",
)

# Docs that must pin the current SDK release.
SDK_DOCS: tuple[str, ...] = (
    "README.md",
    "index.html",
    "sdk/python/README.md",
    "docs/user-guide/quickstart/PYTHON_SDK_QUICKSTART.md",
    "docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md",
)

# Docs whose PUBLIC_API_LOCK.json citations must match the lock version.
LOCK_DOCS: tuple[str, ...] = tuple(
    rel for rel in VERSIONED_DOCS if rel != "docs/reference/CHANGELOG.md"
)
LOCK_CITATION = re.compile(
    r"PUBLIC_API_LOCK\.json`?[ ,(]*(?:\*\*|field |`version` )*`?v?(\d+\.\d+\.\d+)"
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

    contracts_path = repo_root / "docs" / "governance" / "SUBSTRATE_CONTRACTS.json"
    if contracts_path.is_file():
        contracts = json.loads(contracts_path.read_text(encoding="utf-8"))
        substrate_ver = str(contracts.get("substrate_version", ""))
        if substrate_ver != py_ver:
            errors.append(
                f"version mismatch: pyproject.toml={py_ver!r} vs "
                f"SUBSTRATE_CONTRACTS.json={substrate_ver!r}"
            )
    else:
        errors.append("missing status anchor: docs/governance/SUBSTRATE_CONTRACTS.json")

    for rel in dict.fromkeys((*VERSIONED_DOCS, *SDK_DOCS)):
        path = repo_root / rel
        if not path.is_file():
            errors.append(f"missing status anchor: {rel}")
            continue
        text = path.read_text(encoding="utf-8")
        if rel in VERSIONED_DOCS and py_ver not in text:
            errors.append(f"{rel} does not reference current version {py_ver}")
        if rel in SDK_DOCS and f"t81=={py_ver}" not in text:
            errors.append(f"{rel} does not reference current SDK version t81=={py_ver}")
        if rel in LOCK_DOCS and lock_ver:
            for cited in sorted(set(LOCK_CITATION.findall(text))):
                if cited != lock_ver:
                    errors.append(
                        f"{rel} cites PUBLIC_API_LOCK.json {cited}, expected {lock_ver}"
                    )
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
