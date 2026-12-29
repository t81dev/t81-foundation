#!/usr/bin/env python3
"""Fail lychee on broken links, and retry only transient network errors.

Lychee v0.18.1 already retries each request (--max-retries). GitHub still
returns HTTP 503 for individual blob pages for that whole backoff, while the
same URL succeeds on a later crawl. This wrapper starts a new crawl only when
every remaining error is transient. Missing files, HTTP 404, and any
unrecognized status fail immediately.

With --warn-on-exhausted-citations, the exact Investigation 10A citations in
EXHAUSTED_TRANSIENT_CITATIONS become warnings when they are the only errors
left after the retry budget. Permanent statuses on those URLs still fail.
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence


# Status codes lychee itself treats as worth retrying, plus the gateway
# failures GitHub's HTML blob pages return under concurrent crawls.
TRANSIENT_STATUS_CODES = frozenset({408, 429, 500, 502, 503, 504})
LINK_CHECK_FAILURE = 2

# Investigation 10A external citations that hosted runners intermittently see
# as HTTP 429 or timeouts. Matched without the URL fragment.
EXHAUSTED_TRANSIENT_CITATIONS = frozenset(
    {
        "https://ieee-iedm.org/wp-content/uploads/2026/05/2022-IEDM-Archive.pdf",
        "https://it.newsroom.ibm.com/2016-05-20-Gli-scienziati-IBM-a-un-punto-di-svolta-nello-sviluppo-delle-memorie",
        "https://ndclab.nd.edu/publications/",
        "https://www.isscc.org/s/ISSCC2023-PressKit.pdf",
        "https://www.mics.caltech.edu/wp-content/uploads/2019/12/ISSCC2020AdvanceProgram.pdf",
    }
)


@dataclass(frozen=True)
class LinkFailure:
    source: str
    url: str
    text: str
    code: int | None

    def render(self) -> str:
        code = "no-status" if self.code is None else str(self.code)
        url = self.url or "(no url)"
        return f"{self.source}: HTTP {code} {self.text} {url}"


@dataclass(frozen=True)
class Decision:
    kind: str  # "ok", "transient", or "failed"
    messages: tuple[str, ...]
    failures: tuple[LinkFailure, ...] = ()


def _require_int(payload: dict, key: str, default: int = 0) -> int:
    value = payload.get(key, default)
    if type(value) is not int:
        raise ValueError(f"{key} is not an integer")
    return value


def _status_parts(status: object) -> tuple[str, int | None]:
    if not isinstance(status, dict):
        raise ValueError("error status is not an object")
    text = status.get("text", "")
    if not isinstance(text, str):
        raise ValueError("error status text is not a string")
    if "code" not in status or status["code"] is None:
        return text, None
    code = status["code"]
    if type(code) is not int:
        raise ValueError("error status code is not an integer")
    return text, code


def link_failures(payload: dict) -> list[LinkFailure]:
    error_map = payload.get("error_map", {})
    if not isinstance(error_map, dict):
        raise ValueError("error_map is not an object")
    failures: list[LinkFailure] = []
    for source, entries in error_map.items():
        if not isinstance(source, str) or not isinstance(entries, list):
            raise ValueError("error_map entry is malformed")
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError("error_map value is malformed")
            url = entry.get("url", "")
            if not isinstance(url, str):
                raise ValueError("error url is not a string")
            text, code = _status_parts(entry.get("status"))
            failures.append(LinkFailure(source=source, url=url, text=text, code=code))
    return failures


def is_transient(failure: LinkFailure) -> bool:
    if failure.code is not None:
        return failure.code in TRANSIENT_STATUS_CODES
    text = failure.text
    return text == "Timeout" or text.startswith("Timeout (") or text.startswith("Network error")


def decide(payload: dict, exit_code: int) -> Decision:
    try:
        total = _require_int(payload, "total")
        errors = _require_int(payload, "errors")
        timeouts = _require_int(payload, "timeouts")
        unknown = _require_int(payload, "unknown")
        failures = link_failures(payload)
    except ValueError as exc:
        return Decision("failed", (f"unreadable lychee report: {exc}",))

    if exit_code == 0:
        if total <= 0:
            return Decision("failed", ("lychee reported no links; the input set is empty",))
        if errors or timeouts or unknown or failures:
            return Decision(
                "failed",
                ("lychee exited 0 but the report contains failures",),
            )
        return Decision("ok", (f"lychee checked {total} links",))

    if exit_code != LINK_CHECK_FAILURE:
        return Decision("failed", (f"lychee exited {exit_code}",))

    if not failures:
        return Decision(
            "failed",
            ("lychee reported link failures without a parseable error_map",),
        )

    rendered = tuple(failure.render() for failure in failures)
    if all(is_transient(failure) for failure in failures):
        return Decision("transient", rendered, tuple(failures))
    return Decision("failed", rendered, tuple(failures))


def only_listed_citations(decision: Decision) -> bool:
    return (
        decision.kind == "transient"
        and bool(decision.failures)
        and all(
            failure.url.split("#", 1)[0] in EXHAUSTED_TRANSIENT_CITATIONS
            for failure in decision.failures
        )
    )


def lychee_command(binary: str, report: Path, lychee_args: str) -> list[str]:
    # The first pass runs inside lychee-action, which evals the same unquoted
    # argument string. Replay that so shell globs expand identically.
    # bash -c: $0 is the name, $1 the binary, $2 the report, $3 the arg string.
    script = 'eval "$1" --format json --output "$2" $3'
    return [
        "bash",
        "--noprofile",
        "--norc",
        "-c",
        script,
        "lychee-link-check",
        binary,
        str(report),
        lychee_args,
    ]


def _default_runner(command: Sequence[str]) -> int:
    completed = subprocess.run(list(command), check=False)
    return completed.returncode


def _write_summary(text: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(text)
        if not text.endswith("\n"):
            handle.write("\n")


def run_retries(
    report: Path,
    initial_exit_code: int,
    attempts: int,
    sleep_seconds: float,
    command: Sequence[str],
    runner: Callable[[Sequence[str]], int] = _default_runner,
    sleeper: Callable[[float], None] = time.sleep,
    warn_on_exhausted_citations: bool = False,
) -> int:
    if attempts < 1:
        print("lychee: attempt budget must be at least 1", file=sys.stderr)
        return 1

    exit_code = initial_exit_code
    seen: dict[str, None] = {}

    def history() -> str:
        if attempt == 1 or not seen:
            return ""
        print("lychee: all link errors seen across attempts:", file=sys.stderr)
        for line in seen:
            print(f"  {line}", file=sys.stderr)
        return "\nAll link errors seen across attempts:\n\n" + "\n".join(
            f"- {line}" for line in seen
        ) + "\n"

    for attempt in range(1, attempts + 1):
        try:
            payload = json.loads(report.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"lychee: cannot read {report}: {exc}", file=sys.stderr)
            return 1
        if not isinstance(payload, dict):
            print("lychee: report is not a JSON object", file=sys.stderr)
            return 1

        decision = decide(payload, exit_code)
        if decision.kind == "ok":
            message = f"lychee link check passed on attempt {attempt}/{attempts}: {decision.messages[0]}"
            print(message)
            _write_summary(f"### Markdown links\n\n{message}\n" + history())
            return 0

        label = "transient link error(s)" if decision.kind == "transient" else "permanent link error(s)"
        print(f"lychee attempt {attempt}/{attempts}: {label}", file=sys.stderr)
        for line in decision.messages:
            print(f"  {line}", file=sys.stderr)
            seen.setdefault(line, None)

        if (
            attempt == attempts
            and warn_on_exhausted_citations
            and only_listed_citations(decision)
        ):
            for line in decision.messages:
                print(
                    "::warning::Citation availability unverified after retries: " + line
                )
            _write_summary(
                "### Markdown links\n\n"
                f"Lychee passed with unverified citations after {attempt}/{attempts} attempts.\n\n"
                + "\n".join(f"- {line}" for line in decision.messages)
                + "\n"
                + history()
            )
            return 0

        if decision.kind != "transient" or attempt == attempts:
            _write_summary(
                "### Markdown links\n\n"
                f"Lychee failed on attempt {attempt}/{attempts} ({label}).\n\n"
                + "\n".join(f"- {line}" for line in decision.messages)
                + "\n"
                + history()
            )
            return 1

        print(
            f"lychee: every remaining error is transient; "
            f"starting attempt {attempt + 1}/{attempts} after {sleep_seconds:g}s",
            file=sys.stderr,
        )
        if sleep_seconds > 0:
            sleeper(sleep_seconds)
        exit_code = runner(command)
    return 1


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--initial-exit-code", required=True)
    parser.add_argument("--attempts", type=int, default=3)
    parser.add_argument("--sleep-seconds", type=float, default=20)
    parser.add_argument("--lychee-bin", default="lychee")
    parser.add_argument("--lychee-args", required=True)
    parser.add_argument("--warn-on-exhausted-citations", action="store_true")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        initial_exit_code = int(args.initial_exit_code)
    except ValueError:
        print(
            f"lychee: invalid exit code {args.initial_exit_code!r}",
            file=sys.stderr,
        )
        return 1
    # Reject an empty argument string before a retry hides a misconfigured crawl.
    if not shlex.split(args.lychee_args):
        print("lychee: --lychee-args is empty", file=sys.stderr)
        return 1
    command = lychee_command(args.lychee_bin, args.report, args.lychee_args)
    return run_retries(
        report=args.report,
        initial_exit_code=initial_exit_code,
        attempts=args.attempts,
        sleep_seconds=args.sleep_seconds,
        command=command,
        warn_on_exhausted_citations=args.warn_on_exhausted_citations,
    )


if __name__ == "__main__":
    sys.exit(main())
