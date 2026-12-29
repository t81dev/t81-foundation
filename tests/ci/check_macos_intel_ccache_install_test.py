#!/usr/bin/env python3
"""The macOS Intel CI lane must not install ccache through Homebrew.

Homebrew no longer ships Intel x86_64 bottles. `brew install ccache` on
macos-15-intel builds ccache and a large dependency closure from source and
hits the job timeout before configure. The lane installs a pinned official
universal binary instead, and still builds with the image's gcc-14.
"""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
SCRIPT = ROOT / "scripts" / "ci" / "install_ccache_darwin_universal.sh"
EXPECTED_SHA256 = "de1429cbcd37d761c5b01153aa99f6f7df7b9a6796d0bd6661bea72782954c72"
EXPECTED_URL = (
    "https://github.com/ccache/ccache/releases/download/v4.14.4/"
    "ccache-4.14.4-darwin.tar.gz"
)


def macos_install_block(workflow: str) -> str:
    marker = "- name: Install Dependencies (macOS)"
    start = workflow.find(marker)
    if start < 0:
        raise ValueError("macOS dependency step is missing")
    next_step = workflow.find("\n      - name:", start + len(marker))
    if next_step < 0:
        raise ValueError("macOS dependency step has no following step")
    return workflow[start:next_step]


def intel_and_other(block: str) -> tuple[str, str]:
    """Split the macOS install step into the Intel branch and the other branch."""
    if 'macos-x86_64' not in block:
        raise ValueError("macOS install step does not branch on macos-x86_64")
    parts = block.split("else", 1)
    if len(parts) != 2:
        raise ValueError("macOS install step has no else branch")
    return parts[0], parts[1]


def _code_lines(text: str) -> str:
    """Drop full-line shell and YAML comments so prose cannot satisfy a check."""
    kept: list[str] = []
    for line in text.splitlines():
        if line.strip().startswith("#"):
            continue
        kept.append(line)
    return "\n".join(kept)


def install_problems(block: str) -> list[str]:
    intel, other = intel_and_other(block)
    intel_code = _code_lines(intel)
    other_code = _code_lines(other)
    problems: list[str] = []
    if "install_ccache_darwin_universal.sh" not in intel_code:
        problems.append("Intel branch does not install the official ccache binary")
    if "brew install ccache" in intel_code:
        problems.append("Intel branch still installs ccache with Homebrew")
    if "HOMEBREW_NO_INSTALL_UPGRADE=1" not in intel_code:
        problems.append("Intel gcc fallback can still upgrade Homebrew formulae from source")
    if "HOMEBREW_NO_INSTALLED_DEPENDENTS_CHECK=1" not in intel_code:
        problems.append("Intel gcc fallback can still rebuild installed dependents from source")
    if "brew install googletest" in intel_code:
        problems.append("Intel gcc lane does not use Homebrew googletest; do not install it there")
    if "brew install ccache googletest" not in other_code:
        problems.append("non-Intel macOS lane must keep brew install ccache googletest")
    if "gcc-14" not in intel_code or "g++-14" not in intel_code:
        problems.append("Intel lane must keep the gcc-14 toolchain")
    return problems


def check_live() -> list[str]:
    problems: list[str] = []
    if not SCRIPT.is_file():
        return [f"missing {SCRIPT.relative_to(ROOT)}"]
    script = SCRIPT.read_text(encoding="utf-8")
    if EXPECTED_SHA256 not in script:
        problems.append("ccache install script is not pinned to the verified 4.14.4 sha256")
    if EXPECTED_URL not in script:
        problems.append("ccache install script is not pinned to the official 4.14.4 Darwin archive")
    if "openssl dgst -sha256" not in script:
        problems.append("ccache install script does not verify the archive digest")
    try:
        problems.extend(install_problems(macos_install_block(WORKFLOW.read_text(encoding="utf-8"))))
    except ValueError as exc:
        problems.append(str(exc))
    return problems


def check_negative_detector() -> list[str]:
    """The live checker must reject an Intel branch that goes back to Homebrew."""
    sample = """
      - name: Install Dependencies (macOS)
        run: |
          if [ "${{ matrix.platform }}" = "macos-x86_64" ]; then
            brew install ccache googletest
            brew install gcc@14
          else
            brew install ccache googletest
          fi
      - name: Install Dependencies (Windows)
"""
    found = install_problems(macos_install_block(sample))
    if not any("Homebrew" in item for item in found):
        return ["negative detector did not reject brew install ccache on Intel: " + "; ".join(found)]
    return []


def main() -> int:
    failures = check_live() + check_negative_detector()
    if failures:
        print("macos intel ccache install check FAILED")
        for item in failures:
            print(f"  - {item}")
        return 1
    print("macos intel ccache install check PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
