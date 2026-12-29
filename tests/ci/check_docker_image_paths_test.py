#!/usr/bin/env python3
"""Dockerfile COPY sources and demo paths must exist after repo moves.

The v3.0.0 layout move renamed tools/docker/ to cli/docker/ without updating
the image COPY. This check fails when a host COPY path, the in-image demo
exec path, or a demo example path drifts again. It does not build the image.
"""

from __future__ import annotations

import re
import tempfile
from pathlib import Path, PurePosixPath


_COPY_RE = re.compile(
    r'^COPY\s+(?:--from=\S+\s+)?(?:"([^"]+)"|(\S+))\s+(?:"([^"]+)"|(\S+))\s*$'
)
_ENTRYPOINT_RE = re.compile(r"^ENTRYPOINT\s+\[(.+)\]\s*$", re.MULTILINE)
_EXEC_DEMO_RE = re.compile(r"^\s*exec\s+(\S*demo\.sh)\s*$", re.MULTILINE)
_EXAMPLES_RE = re.compile(r"^EXAMPLES=(\S+)\s*$", re.MULTILINE)
_EXAMPLE_USE_RE = re.compile(r"\$EXAMPLES/([A-Za-z0-9_./-]+)")


def _unquote_jsonish(items: str) -> list[str]:
    return re.findall(r'"([^"]+)"', items)


def host_copy_pairs(dockerfile: str) -> list[tuple[str, str]]:
    """Return (source, dest) for COPY instructions that read the build context."""
    pairs: list[tuple[str, str]] = []
    for raw in dockerfile.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line.startswith("COPY ") or line.startswith("COPY --from="):
            continue
        match = _COPY_RE.match(line)
        if match is None:
            raise ValueError(f"unparsed COPY instruction: {line}")
        src = match.group(1) or match.group(2)
        dest = match.group(3) or match.group(4)
        pairs.append((src, dest))
    return pairs


def _image_path(dest_dir: str, name: str) -> str:
    """Image paths stay POSIX even when this check runs on Windows."""
    return (PurePosixPath(dest_dir.rstrip("/")) / name).as_posix()


def check_image_paths(
    root: Path,
    dockerfile: str,
    entrypoint: str,
    demo: str,
    *,
    scripts_rel: str = "cli/docker",
) -> list[str]:
    """Return human-readable problems. Empty means the image inputs line up."""
    problems: list[str] = []
    try:
        copies = host_copy_pairs(dockerfile)
    except ValueError as exc:
        return [str(exc)]

    for src, _dest in copies:
        if src == ".":
            continue
        host = root / src
        if not host.exists():
            problems.append(f"Dockerfile COPY source does not exist: {src}")

    script_copies = [
        (src, dest)
        for src, dest in copies
        if src.rstrip("/") == scripts_rel
    ]
    if len(script_copies) != 1:
        problems.append(
            f"Dockerfile must COPY {scripts_rel}/ exactly once, found {len(script_copies)}"
        )
        return problems
    _src, script_dest = script_copies[0]

    demo_exec = _EXEC_DEMO_RE.findall(entrypoint)
    expected_demo = _image_path(script_dest, "demo.sh")
    if demo_exec != [expected_demo]:
        problems.append(
            f"entrypoint demo exec is {demo_exec or ['<missing>']}, expected {expected_demo}"
        )

    entry_match = _ENTRYPOINT_RE.search(dockerfile)
    expected_entry = _image_path(script_dest, "entrypoint.sh")
    entry_args = _unquote_jsonish(entry_match.group(1)) if entry_match else []
    if entry_args != [expected_entry]:
        problems.append(
            f"Dockerfile ENTRYPOINT is {entry_args or ['<missing>']}, expected [{expected_entry}]"
        )

    example_copies = [
        (src, dest) for src, dest in copies if src.rstrip("/") == "examples"
    ]
    if len(example_copies) != 1:
        problems.append(
            f"Dockerfile must COPY examples/ exactly once, found {len(example_copies)}"
        )
        return problems
    _example_src, example_dest = example_copies[0]
    example_roots = _EXAMPLES_RE.findall(demo)
    expected_examples = example_dest.rstrip("/")
    if example_roots != [expected_examples]:
        problems.append(
            f"demo.sh EXAMPLES is {example_roots or ['<missing>']}, expected {expected_examples}"
        )
        return problems

    for rel in _EXAMPLE_USE_RE.findall(demo):
        host = root / "examples" / rel
        if not host.is_file():
            problems.append(f"demo.sh example is not a file: examples/{rel}")
    return problems


def check_builder_certificates(dockerfile: str) -> list[str]:
    """The builder stage needs CA certificates for TLS-verified downloads."""
    stages = re.split(r"^FROM\s+", dockerfile, flags=re.MULTILINE)
    builder = stages[1] if len(stages) > 1 else ""
    instructions = "\n".join(
        line for line in builder.splitlines() if not line.lstrip().startswith("#")
    )
    if re.search(r"(?<![\w-])ca-certificates(?![\w-])", instructions):
        return []
    return ["Dockerfile builder stage must install ca-certificates"]


def _live_problems(root: Path) -> list[str]:
    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
    entrypoint = (root / "cli/docker/entrypoint.sh").read_text(encoding="utf-8")
    demo = (root / "cli/docker/demo.sh").read_text(encoding="utf-8")
    return check_image_paths(root, dockerfile, entrypoint, demo) + check_builder_certificates(
        dockerfile
    )


def _negative_missing_copy() -> list[str]:
    with tempfile.TemporaryDirectory(prefix="t81-docker-paths-") as tmp:
        root = Path(tmp)
        (root / "examples").mkdir()
        (root / "examples" / "core-language").mkdir(parents=True)
        (root / "examples" / "core-language" / "hello.t81").write_text("fn main() {}\n", encoding="utf-8")
        dockerfile = "\n".join(
            [
                "COPY tools/docker/ /t81/tools/docker/",
                "COPY examples/ /t81/examples/",
                'ENTRYPOINT ["/t81/tools/docker/entrypoint.sh"]',
            ]
        )
        entrypoint = "exec /t81/tools/docker/demo.sh\n"
        demo = "EXAMPLES=/t81/examples\nshow_source \"$EXAMPLES/core-language/hello.t81\"\n"
        return check_image_paths(root, dockerfile, entrypoint, demo)


def _negative_demo_path() -> list[str]:
    with tempfile.TemporaryDirectory(prefix="t81-docker-paths-") as tmp:
        root = Path(tmp)
        (root / "cli/docker").mkdir(parents=True)
        (root / "examples" / "gone").mkdir(parents=True)
        dockerfile = "\n".join(
            [
                "COPY cli/docker/ /t81/tools/docker/",
                "COPY examples/ /t81/examples/",
                'ENTRYPOINT ["/t81/tools/docker/entrypoint.sh"]',
            ]
        )
        entrypoint = "exec /t81/docker/demo.sh\n"
        demo = "EXAMPLES=/t81/examples\nshow_source \"$EXAMPLES/missing.t81\"\n"
        return check_image_paths(root, dockerfile, entrypoint, demo)


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    failures: list[str] = []

    if _image_path("/t81/tools/docker/", "demo.sh") != "/t81/tools/docker/demo.sh":
        failures.append("image paths must stay POSIX, independent of the host OS")

    live = _live_problems(root)
    if live:
        failures.append("live repository Dockerfile/demo paths:")
        failures.extend(f"  - {item}" for item in live)

    if not check_builder_certificates(
        "FROM ubuntu AS builder\n# ca-certificates\nRUN apt-get install -y cmake\n"
        "FROM ubuntu\nRUN apt-get install -y ca-certificates\n"
    ):
        failures.append("negative certificate check did not report missing ca-certificates")

    missing_copy = _negative_missing_copy()
    if not any("tools/docker/" in item for item in missing_copy):
        failures.append(
            "negative COPY check did not report missing tools/docker/: "
            + "; ".join(missing_copy)
        )

    demo_drift = _negative_demo_path()
    if not any("entrypoint demo exec" in item for item in demo_drift):
        failures.append(
            "negative entrypoint check did not report /t81/docker/demo.sh: "
            + "; ".join(demo_drift)
        )
    if not any("examples/missing.t81" in item for item in demo_drift):
        failures.append(
            "negative demo check did not report examples/missing.t81: "
            + "; ".join(demo_drift)
        )

    if failures:
        print("docker image path check FAILED")
        for line in failures:
            print(line)
        return 1

    print("docker image path check PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
