#!/usr/bin/env python3
"""Rerun a failed workflow once when GitHub never assigned a hosted runner.

A runner miss is a cancelled job with no runner, no steps, and GitHub's
"not acquired by Runner" annotation. The run is rerun only on its first
attempt and only when every other unsuccessful job is skipped or is the
aggregate quality gate. Real build and test failures are left alone, and so
is a pull request run that a newer commit has superseded.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Callable

AGGREGATE_GATES = frozenset({"quality gate / required"})
NOT_ACQUIRED = "was not acquired by Runner"
PASSING = frozenset({"success", "skipped", "neutral"})

Api = Callable[[str, str], object]


@dataclass(frozen=True)
class Verdict:
    rerun: bool
    reason: str


def is_unacquired(job: dict) -> bool:
    return (
        job.get("conclusion") == "cancelled"
        and not job.get("runner_id")
        and not job.get("runner_name")
        and not job.get("steps")
    )


def decide(run: dict, jobs: list[dict], annotations: Callable[[int], list[str]]) -> Verdict:
    if run.get("conclusion") != "failure":
        return Verdict(False, f"run conclusion is {run.get('conclusion')}")
    if run.get("run_attempt") != 1:
        return Verdict(False, f"run is already on attempt {run.get('run_attempt')}")
    head = (run.get("head_repository") or {}).get("full_name")
    base = (run.get("repository") or {}).get("full_name")
    if not head or head != base:
        return Verdict(False, "run head is outside this repository")

    misses: list[dict] = []
    for job in jobs:
        conclusion = job.get("conclusion")
        name = str(job.get("name", "")).strip()
        if conclusion in PASSING:
            continue
        if is_unacquired(job):
            misses.append(job)
            continue
        if conclusion == "failure" and name in AGGREGATE_GATES:
            continue
        return Verdict(False, f"{name} ended {conclusion}")

    if not misses:
        return Verdict(False, "no job was left without a runner")
    for job in misses:
        if not any(NOT_ACQUIRED in message for message in annotations(job["id"])):
            return Verdict(False, f"{str(job.get('name', '')).strip()} has no runner-miss annotation")
    names = ", ".join(str(job.get("name", "")).strip() for job in misses)
    return Verdict(True, f"no hosted runner was acquired for {names}")


def github_api(token: str, base_url: str = "https://api.github.com") -> Api:
    def call(method: str, path: str) -> object:
        request = urllib.request.Request(
            base_url + path,
            method=method,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "t81-foundation-ci-rerun/1.0",
            },
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read()
        return json.loads(body) if body else {}

    return call


def handle(api: Api, repo: str, run_id: int, dry_run: bool = False) -> Verdict:
    prefix = f"/repos/{repo}"
    run = api("GET", f"{prefix}/actions/runs/{run_id}")
    jobs: list[dict] = []
    page = 1
    while True:
        payload = api("GET", f"{prefix}/actions/runs/{run_id}/jobs?filter=latest&per_page=100&page={page}")
        batch = payload.get("jobs", [])
        jobs.extend(batch)
        if not batch or len(jobs) >= payload.get("total_count", 0):
            break
        page += 1

    def annotations(job_id: int) -> list[str]:
        items = api("GET", f"{prefix}/check-runs/{job_id}/annotations?per_page=100")
        return [str(item.get("message", "")) for item in items]

    verdict = decide(run, jobs, annotations)
    if verdict.rerun and run.get("event") == "pull_request":
        branch = urllib.parse.quote(str(run.get("head_branch", "")), safe="")
        latest = api(
            "GET",
            f"{prefix}/actions/workflows/{run.get('workflow_id')}/runs"
            f"?event=pull_request&branch={branch}&per_page=1",
        ).get("workflow_runs", [])
        if latest and latest[0].get("id") != run_id:
            verdict = Verdict(False, f"superseded by run {latest[0].get('id')}")
    if verdict.rerun and not dry_run:
        api("POST", f"{prefix}/actions/runs/{run_id}/rerun-failed-jobs")
    return verdict


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--run-id", type=int, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        print("GITHUB_TOKEN is not set", file=sys.stderr)
        return 1
    verdict = handle(github_api(token), args.repo, args.run_id, args.dry_run)
    action = "rerun" if verdict.rerun else "no rerun"
    if args.dry_run:
        action = f"dry run: {action}"
    print(f"run {args.run_id}: {action} ({verdict.reason})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
