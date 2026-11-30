"""apt_retry.sh retries a dropped mirror connection and still fails persistent errors."""

import os
import stat
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/ci/apt_retry.sh"


class AptRetryTests(unittest.TestCase):
    def _bin(self, directory: Path, name: str, body: str) -> None:
        path = directory / name
        path.write_text(textwrap.dedent(body), encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IEXEC)

    def _run(self, root: Path, attempts: str, *args: str) -> subprocess.CompletedProcess[str]:
        env = {
            **os.environ,
            "PATH": f"{root}{os.pathsep}{os.environ['PATH']}",
            "APT_RETRY_ATTEMPTS": attempts,
            "APT_RETRY_DELAY_SECONDS": "0",
        }
        return subprocess.run(
            ["bash", str(SCRIPT), *args],
            check=False,
            text=True,
            capture_output=True,
            env=env,
        )

    def test_retries_a_connection_failure_then_installs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = root / "state"
            self._bin(
                root,
                "sudo",
                """\
                #!/usr/bin/env bash
                exec "$@"
                """,
            )
            self._bin(
                root,
                "apt-get",
                """\
                #!/usr/bin/env bash
                set -euo pipefail
                if [[ "$1" == "update" ]]; then
                  exit 0
                fi
                count=0
                if [[ -f "%s" ]]; then
                  count=$(cat "%s")
                fi
                count=$((count + 1))
                echo "$count" > "%s"
                if [[ "$count" -lt 3 ]]; then
                  echo "Connection failed" >&2
                  exit 100
                fi
                exit 0
                """
                % (state, state, state),
            )
            completed = self._run(root, "3", "-y", "libgmock-dev")
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(state.read_text(encoding="utf-8").strip(), "3")
            self.assertIn("attempt 1/3", completed.stderr)

    def test_persistent_apt_failure_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._bin(
                root,
                "sudo",
                """\
                #!/usr/bin/env bash
                exec "$@"
                """,
            )
            self._bin(
                root,
                "apt-get",
                """\
                #!/usr/bin/env bash
                if [[ "$1" == "update" ]]; then
                  exit 0
                fi
                echo "E: Unable to locate package missing-package" >&2
                exit 100
                """,
            )
            completed = self._run(root, "2", "-y", "missing-package")
        self.assertEqual(completed.returncode, 100)
        self.assertIn("failed after 2 attempts", completed.stderr)


if __name__ == "__main__":
    unittest.main()
