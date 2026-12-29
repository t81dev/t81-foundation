"""Only a first-attempt runner miss triggers an automatic rerun."""

import importlib.util
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "scripts/ci/rerun_unacquired_runner.py"
WORKFLOW = ROOT / ".github/workflows/rerun-unacquired-runner.yml"

spec = importlib.util.spec_from_file_location("rerun_unacquired_runner", MODULE_PATH)
assert spec is not None and spec.loader is not None
rerun = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = rerun
spec.loader.exec_module(rerun)

REPO = "t81dev/t81-foundation"
MISS_NOTE = "The job was not acquired by Runner of type hosted even after multiple attempts"


def run_record(**overrides):
    record = {
        "conclusion": "failure",
        "run_attempt": 1,
        "head_repository": {"full_name": REPO},
        "repository": {"full_name": REPO},
    }
    record.update(overrides)
    return record


def job(job_id, name, conclusion, acquired=True):
    return {
        "id": job_id,
        "name": name,
        "conclusion": conclusion,
        "runner_id": 1000 if acquired else 0,
        "runner_name": "GitHub Actions 1000" if acquired else "",
        "steps": [{"name": "Set up job"}] if acquired else [],
    }


MISS = job(1, "build / macos-arm64 / clang", "cancelled", acquired=False)
OK = job(2, "build / linux-x86_64 / gcc", "success")
SKIPPED = job(3, "gate / t3k cross-arch bit-identity", "skipped", acquired=False)
GATE = job(4, "quality gate / required", "failure")


class FakeApi:
    def __init__(self, run, jobs, note=MISS_NOTE):
        self.run, self.jobs, self.note = run, jobs, note
        self.posts = []
        self.latest = 42

    def __call__(self, method, path):
        if method == "POST":
            self.posts.append(path)
            return {}
        if "/annotations" in path:
            return [{"message": self.note}]
        if "/actions/workflows/" in path:
            return {"workflow_runs": [{"id": self.latest}]}
        if "/jobs" in path:
            return {"total_count": len(self.jobs), "jobs": self.jobs}
        return self.run


class RerunTests(unittest.TestCase):
    def check(self, run=None, jobs=None, note=MISS_NOTE, dry_run=False):
        api = FakeApi(run or run_record(), jobs or [MISS, OK, SKIPPED, GATE], note)
        verdict = rerun.handle(api, REPO, 42, dry_run=dry_run)
        return verdict, api.posts

    def test_runner_miss_reruns_failed_jobs(self):
        verdict, posts = self.check()
        self.assertTrue(verdict.rerun)
        self.assertEqual(posts, [f"/repos/{REPO}/actions/runs/42/rerun-failed-jobs"])

    def test_determinism_miss_reruns(self):
        verdict, posts = self.check(jobs=[MISS, OK, SKIPPED])
        self.assertTrue(verdict.rerun)
        self.assertEqual(len(posts), 1)

    def test_superseded_pull_request_run_is_left_alone(self):
        record = run_record(event="pull_request", head_branch="fix/example", workflow_id=7)
        verdict, posts = self.check(run=record)
        self.assertTrue(verdict.rerun)
        self.assertEqual(len(posts), 1)

        api = FakeApi(record, [MISS, OK, GATE])
        api.latest = 43
        verdict = rerun.handle(api, REPO, 42)
        self.assertFalse(verdict.rerun)
        self.assertIn("superseded by run 43", verdict.reason)
        self.assertEqual(api.posts, [])

    def test_dry_run_does_not_post(self):
        verdict, posts = self.check(dry_run=True)
        self.assertTrue(verdict.rerun)
        self.assertEqual(posts, [])

    def test_other_failures_are_left_alone(self):
        cases = [
            {"run": run_record(run_attempt=2)},
            {"run": run_record(conclusion="cancelled")},
            {"run": run_record(head_repository={"full_name": "someone/fork"})},
            {"jobs": [MISS, job(5, "lint / spec & docs", "failure"), GATE]},
            {"jobs": [job(6, "static analysis / clang-tidy", "cancelled"), GATE]},
            {"jobs": [OK, GATE]},
            {"note": "The operation was canceled."},
        ]
        for case in cases:
            with self.subTest(case=case):
                verdict, posts = self.check(**case)
                self.assertFalse(verdict.rerun)
                self.assertEqual(posts, [])

    def test_workflow_watches_macos_ci_workflows(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        for name in (
            "ci.yml",
            "cross-platform-determinism.yml",
            "research-commons.yml",
            "python-wheels.yml",
        ):
            lines = (ROOT / ".github/workflows" / name).read_text(encoding="utf-8").splitlines()
            title = next(line for line in lines if line.startswith("name: "))
            self.assertIn(f"- {title.removeprefix('name: ')}\n", text)
        self.assertIn("scripts/ci/rerun_unacquired_runner.py", text)
        self.assertIn("github.event.workflow_run.run_attempt == 1", text)
        self.assertNotIn("ref:", text)

    def test_pull_request_workflows_cancel_superseded_runs(self):
        for path in sorted((ROOT / ".github/workflows").glob("*.yml")):
            text = path.read_text(encoding="utf-8")
            if "\n  pull_request:" not in text:
                continue
            with self.subTest(workflow=path.name):
                self.assertIn("github.event_name == 'pull_request' && github.ref || github.run_id", text)
                self.assertIn("cancel-in-progress: ${{ github.event_name == 'pull_request' }}", text)


if __name__ == "__main__":
    unittest.main()
