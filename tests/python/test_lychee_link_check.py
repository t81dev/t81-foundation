"""The lychee wrapper retries transient GitHub failures and fails closed otherwise."""

import importlib.util
import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "scripts/ci/lychee_link_check.py"
WORKFLOW = ROOT / ".github/workflows/ci.yml"

spec = importlib.util.spec_from_file_location("lychee_link_check", MODULE_PATH)
assert spec is not None and spec.loader is not None
lychee_link_check = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = lychee_link_check
spec.loader.exec_module(lychee_link_check)


def report(error_map=None, total=4, errors=None, timeouts=0, unknown=0):
    if error_map is None:
        error_map = {}
    if errors is None:
        errors = sum(len(entries) for entries in error_map.values())
    return {
        "total": total,
        "errors": errors,
        "timeouts": timeouts,
        "unknown": unknown,
        "error_map": error_map,
    }


def failure(url, text, code=None):
    status = {"text": text}
    if code is not None:
        status["code"] = code
    return {"url": url, "status": status}


class DecideTests(unittest.TestCase):
    def test_success_requires_a_nonempty_crawl(self):
        decision = lychee_link_check.decide(report(total=12), 0)
        self.assertEqual(decision.kind, "ok")
        decision = lychee_link_check.decide(report(total=0), 0)
        self.assertEqual(decision.kind, "failed")

    def test_http_503_is_transient_and_404_is_not(self):
        url = "https://github.com/t81dev/t81-foundation/blob/main/docs/research/TERNARY_ADVANTAGE_CANDIDATES.md"
        source = "docs/research/TERNARY_ADVANTAGE_DECISION_MATRIX.md"
        transient = lychee_link_check.decide(
            report({source: [failure(url, "Network error", 503)]}),
            2,
        )
        self.assertEqual(transient.kind, "transient")
        self.assertIn("503", transient.messages[0])

        permanent = lychee_link_check.decide(
            report({source: [failure(url, "Network error", 404)]}),
            2,
        )
        self.assertEqual(permanent.kind, "failed")

    def test_mixed_503_and_404_fails_without_a_retry_classification(self):
        payload = report(
            {
                "docs/a.md": [failure("https://example.invalid/a", "Network error", 503)],
                "docs/b.md": [failure("https://example.invalid/b", "Network error", 404)],
            }
        )
        decision = lychee_link_check.decide(payload, 2)
        self.assertEqual(decision.kind, "failed")
        self.assertEqual(len(decision.messages), 2)

    def test_codeless_network_and_timeout_errors_are_transient(self):
        network = lychee_link_check.decide(
            report({"docs/a.md": [failure("https://example.invalid/a", "Network error")]}),
            2,
        )
        timeout = lychee_link_check.decide(
            report({"docs/a.md": [failure("https://example.invalid/a", "Timeout")]}),
            2,
        )
        self.assertEqual(network.kind, "transient")
        self.assertEqual(timeout.kind, "transient")

    def test_local_miss_and_forbidden_fail_immediately(self):
        missing = lychee_link_check.decide(
            report({"docs/a.md": [failure("file:///missing.md", "Cannot find file")]}),
            2,
        )
        forbidden = lychee_link_check.decide(
            report({"docs/a.md": [failure("https://example.invalid/a", "Network error", 403)]}),
            2,
        )
        self.assertEqual(missing.kind, "failed")
        self.assertEqual(forbidden.kind, "failed")

    def test_gateway_codes_are_transient(self):
        entries = [
            failure(f"https://example.invalid/{code}", "Network error", code)
            for code in (408, 429, 500, 502, 503, 504)
        ]
        decision = lychee_link_check.decide(report({"docs/a.md": entries}), 2)
        self.assertEqual(decision.kind, "transient")

    def test_exit_2_without_error_entries_fails_closed(self):
        decision = lychee_link_check.decide(report(errors=1), 2)
        self.assertEqual(decision.kind, "failed")

    def test_nonzero_tool_failure_is_not_retried(self):
        decision = lychee_link_check.decide(report(), 1)
        self.assertEqual(decision.kind, "failed")

    def test_success_exit_with_recorded_errors_fails_closed(self):
        payload = report(
            {"docs/a.md": [failure("https://example.invalid/a", "Network error", 503)]},
            errors=1,
        )
        decision = lychee_link_check.decide(payload, 0)
        self.assertEqual(decision.kind, "failed")

    def test_malformed_report_fails_closed(self):
        decision = lychee_link_check.decide({"total": 1, "errors": 0, "timeouts": 0, "unknown": 0, "error_map": []}, 0)
        self.assertEqual(decision.kind, "failed")
        self.assertIn("unreadable", decision.messages[0])


class RetryTests(unittest.TestCase):
    def test_permanent_failure_does_not_run_another_crawl(self):
        calls = []

        def runner(command):
            calls.append(command)
            return 0

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lychee.json"
            path.write_text(
                json.dumps(
                    report(
                        {
                            "docs/a.md": [
                                failure("https://example.invalid/missing", "Network error", 404)
                            ]
                        }
                    )
                ),
                encoding="utf-8",
            )
            code = lychee_link_check.run_retries(
                report=path,
                initial_exit_code=2,
                attempts=3,
                sleep_seconds=0,
                command=["lychee"],
                runner=runner,
                sleeper=lambda _seconds: calls.append("slept"),
            )
        self.assertEqual(code, 1)
        self.assertEqual(calls, [])

    def test_transient_failure_retries_then_accepts_a_clean_crawl(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lychee.json"
            path.write_text(
                json.dumps(
                    report({"docs/a.md": [failure("https://example.invalid/a", "Network error", 503)]})
                ),
                encoding="utf-8",
            )
            calls = {"n": 0}

            def runner(_command):
                calls["n"] += 1
                path.write_text(json.dumps(report(total=8)), encoding="utf-8")
                return 0

            code = lychee_link_check.run_retries(
                report=path,
                initial_exit_code=2,
                attempts=3,
                sleep_seconds=0,
                command=["lychee"],
                runner=runner,
            )
        self.assertEqual(code, 0)
        self.assertEqual(calls["n"], 1)

    def test_transient_failures_still_fail_after_the_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lychee.json"
            payload = report(
                {"docs/a.md": [failure("https://example.invalid/a", "Network error", 503)]}
            )
            path.write_text(json.dumps(payload), encoding="utf-8")

            def runner(_command):
                path.write_text(json.dumps(payload), encoding="utf-8")
                return 2

            code = lychee_link_check.run_retries(
                report=path,
                initial_exit_code=2,
                attempts=2,
                sleep_seconds=0,
                command=["lychee"],
                runner=runner,
            )
        self.assertEqual(code, 1)

    def test_cli_retries_through_the_same_shell_evaluation_as_the_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report_path = root / "lychee.json"
            report_path.write_text(
                json.dumps(
                    report(
                        {
                            "docs/a.md": [
                                failure(
                                    "https://github.com/t81dev/t81-foundation/blob/main/docs/research/TERNARY_ADVANTAGE_CANDIDATES.md",
                                    "Network error",
                                    503,
                                )
                            ]
                        }
                    )
                ),
                encoding="utf-8",
            )
            binary = root / "lychee"
            binary.write_text(
                textwrap.dedent(
                    """\
                    #!/usr/bin/env python3
                    import json
                    import sys
                    from pathlib import Path

                    output = Path(sys.argv[sys.argv.index("--output") + 1])
                    output.write_text(json.dumps({
                        "total": 3,
                        "errors": 0,
                        "timeouts": 0,
                        "unknown": 0,
                        "error_map": {},
                    }))
                    raise SystemExit(0)
                    """
                ),
                encoding="utf-8",
            )
            binary.chmod(0o755)
            completed = subprocess.run(
                [
                    sys.executable,
                    str(MODULE_PATH),
                    "--report",
                    str(report_path),
                    "--initial-exit-code",
                    "2",
                    "--attempts",
                    "2",
                    "--sleep-seconds",
                    "0",
                    "--lychee-bin",
                    str(binary),
                    "--lychee-args",
                    '--verbose --exclude "http://localhost*" docs/**/*.md',
                ],
                check=False,
                text=True,
                capture_output=True,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("passed on attempt 2/2", completed.stdout)


class WorkflowContractTests(unittest.TestCase):
    def test_ci_retries_transient_lychee_failures_without_dropping_excludes(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("lycheeVersion: v0.18.1", text)
        self.assertIn("fail: false", text)
        self.assertIn("format: json", text)
        self.assertIn("checkbox: false", text)
        self.assertIn("args: ${{ env.LYCHEE_ARGS }}", text)
        self.assertIn("scripts/ci/lychee_link_check.py", text)
        start = text.index("      LYCHEE_ARGS: >-")
        body = []
        for line in text[start:].splitlines()[1:]:
            if line.startswith("        ") and line.strip():
                body.append(line.strip())
                continue
            break
        args = " ".join(body)
        for required in (
            "--max-retries 3",
            "--retry-wait-time 5",
            "--max-concurrency 16",
            '--exclude "http://localhost*"',
            '--exclude "https://github.com/t81dev/t81-foundation/edit*"',
            '--exclude "https://github.com/t81dev/t81-foundation/stargazers"',
            '--exclude "https://www.mdpi.com/*"',
            '--exclude "https://fossies.org/*"',
            '--exclude "https://github.com/ggerganov/*"',
            '--exclude "https://www.researchgate.net/*"',
            '--exclude "https://medium.com/*"',
            '--exclude "https://t81dev.medium.com/*"',
            '--exclude "https://www.reddit.com/*"',
            "--exclude '^https://deepwiki[.]com/(badge[.]svg|t81dev/t81-foundation)$'",
            "--exclude '^https://research[.]ibm[.]com/publications/"
            "multilevel-cell-phase-change-memory-a-viable-technology$'",
            ".github/**/*.md",
            "spec/**/*.md",
            "docs/**/*.md",
            "README.md",
            "CONTRIBUTING.md",
            "--root-dir ${{ github.workspace }}",
        ):
            self.assertIn(required, args)


if __name__ == "__main__":
    unittest.main()
