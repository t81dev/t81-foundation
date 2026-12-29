"""apt_retry.sh retries a dropped mirror connection and still fails persistent errors.

An empty Ubuntu 26.04 deb822 source is restored before apt-get update. A healthy
source, and a host with no ubuntu.sources file, is left unchanged.
"""

import os
import stat
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path
from typing import Dict, Optional


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/ci/apt_retry.sh"


class AptRetryTests(unittest.TestCase):
    def _bin(self, directory: Path, name: str, body: str) -> None:
        path = directory / name
        path.write_text(textwrap.dedent(body), encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IEXEC)

    def _run(
        self,
        root: Path,
        attempts: str,
        *args: str,
        extra_env: Optional[Dict[str, str]] = None,
    ) -> subprocess.CompletedProcess[str]:
        env = {
            **os.environ,
            "PATH": f"{root}{os.pathsep}{os.environ['PATH']}",
            "APT_RETRY_ATTEMPTS": attempts,
            "APT_RETRY_DELAY_SECONDS": "0",
            # Keep the host apt configuration out of the unit test.
            "APT_UBUNTU_SOURCES": str(root / "no-ubuntu.sources"),
            "APT_UBUNTU_SOURCES_TEMPLATE": str(root / "no-template"),
            "APT_MIRROR_LIST": str(root / "no-mirrors"),
            "APT_OS_RELEASE": str(root / "no-os-release"),
        }
        if extra_env:
            env.update(extra_env)
        return subprocess.run(
            ["bash", str(SCRIPT), *args],
            check=False,
            text=True,
            capture_output=True,
            env=env,
        )

    def _apt_get_requires_deb_source(self, directory: Path) -> None:
        self._bin(
            directory,
            "apt-get",
            """\
            #!/usr/bin/env bash
            set -euo pipefail
            if [[ "${1:-}" == "update" || "${1:-}" == "install" ]]; then
              if ! grep -Eq '^[[:space:]]*Types:[[:space:]]+deb([[:space:]]|$)' "${APT_UBUNTU_SOURCES}"; then
                echo "E: Package 'build-essential' has no installation candidate" >&2
                exit 100
              fi
            fi
            exit 0
            """,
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

    def test_empty_ubuntu_sources_restored_from_concrete_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources = root / "ubuntu.sources"
            template = root / "template.sources"
            sources.write_text("", encoding="utf-8")
            template.write_text(
                "\n".join(
                    [
                        "## rendered by the image build",
                        "Types: deb",
                        "URIs: mirror+file:/etc/apt/apt-mirrors.txt",
                        "Suites: resolute resolute-updates resolute-backports",
                        "Components: main universe restricted multiverse",
                        "Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            self._bin(
                root,
                "sudo",
                """\
                #!/usr/bin/env bash
                exec "$@"
                """,
            )
            self._apt_get_requires_deb_source(root)
            completed = self._run(
                root,
                "1",
                "-y",
                "build-essential",
                extra_env={
                    "APT_UBUNTU_SOURCES": str(sources),
                    "APT_UBUNTU_SOURCES_TEMPLATE": str(template),
                },
            )
            restored = sources.read_text(encoding="utf-8")
            template_text = template.read_text(encoding="utf-8")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(restored, template_text)
        self.assertIn("restoring it from", completed.stderr)
        self.assertNotIn("writing a", completed.stderr)

    def test_unrendered_template_falls_back_to_mirror_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources = root / "ubuntu.sources"
            template = root / "template.sources"
            mirrors = root / "apt-mirrors.txt"
            os_release = root / "os-release"
            sources.write_text("## cloud-init wrote nothing\n", encoding="utf-8")
            template.write_text(
                "Types: deb\nURIs: {{mirror}}\nSuites: {{codename}}\n",
                encoding="utf-8",
            )
            mirrors.write_text(
                "http://us-west-2.ec2.archive.ubuntu.com/ubuntu/\tpriority:1\n",
                encoding="utf-8",
            )
            os_release.write_text('VERSION_CODENAME=resolute\n', encoding="utf-8")
            self._bin(
                root,
                "sudo",
                """\
                #!/usr/bin/env bash
                exec "$@"
                """,
            )
            self._apt_get_requires_deb_source(root)
            completed = self._run(
                root,
                "1",
                "-y",
                "cmake",
                extra_env={
                    "APT_UBUNTU_SOURCES": str(sources),
                    "APT_UBUNTU_SOURCES_TEMPLATE": str(template),
                    "APT_MIRROR_LIST": str(mirrors),
                    "APT_OS_RELEASE": str(os_release),
                },
            )
            restored = sources.read_text(encoding="utf-8")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("writing a resolute archive source", completed.stderr)
        self.assertIn(f"URIs: mirror+file:{mirrors}", restored)
        self.assertIn("Suites: resolute resolute-updates resolute-backports", restored)
        self.assertIn("Suites: resolute-security", restored)
        self.assertNotIn("{{", restored)

    def test_healthy_ubuntu_sources_is_not_rewritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources = root / "ubuntu.sources"
            template = root / "template.sources"
            original = "Types: deb\nURIs: http://archive.ubuntu.com/ubuntu/\nSuites: noble\n"
            sources.write_text(original, encoding="utf-8")
            template.write_text(
                "Types: deb\nURIs: http://example.invalid/ubuntu/\nSuites: resolute\n",
                encoding="utf-8",
            )
            self._bin(
                root,
                "sudo",
                """\
                #!/usr/bin/env bash
                if [[ "${1:-}" == "apt-get" ]]; then
                  shift
                  exec apt-get "$@"
                fi
                echo "sudo repair should not run: $*" >&2
                exit 1
                """,
            )
            self._bin(
                root,
                "apt-get",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )
            completed = self._run(
                root,
                "1",
                "-y",
                "cmake",
                extra_env={
                    "APT_UBUNTU_SOURCES": str(sources),
                    "APT_UBUNTU_SOURCES_TEMPLATE": str(template),
                },
            )
            kept = sources.read_text(encoding="utf-8")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(kept, original)
        self.assertNotIn("sudo repair should not run", completed.stderr)

    def test_absent_ubuntu_sources_is_not_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources = root / "missing.sources"
            self._bin(
                root,
                "sudo",
                """\
                #!/usr/bin/env bash
                if [[ "${1:-}" == "apt-get" ]]; then
                  shift
                  exec apt-get "$@"
                fi
                echo "sudo repair should not run: $*" >&2
                exit 1
                """,
            )
            self._bin(
                root,
                "apt-get",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )
            completed = self._run(
                root,
                "1",
                "-y",
                "cmake",
                extra_env={"APT_UBUNTU_SOURCES": str(sources)},
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertFalse(sources.exists())
        self.assertNotIn("sudo repair should not run", completed.stderr)

    def test_missing_mirror_list_uses_ubuntu_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources = root / "ubuntu.sources"
            os_release = root / "os-release"
            sources.write_text("", encoding="utf-8")
            os_release.write_text("VERSION_CODENAME=noble\n", encoding="utf-8")
            self._bin(
                root,
                "sudo",
                """\
                #!/usr/bin/env bash
                exec "$@"
                """,
            )
            self._apt_get_requires_deb_source(root)
            completed = self._run(
                root,
                "1",
                "-y",
                "ninja-build",
                extra_env={
                    "APT_UBUNTU_SOURCES": str(sources),
                    "APT_UBUNTU_SOURCES_TEMPLATE": str(root / "absent-template"),
                    "APT_MIRROR_LIST": str(root / "absent-mirrors"),
                    "APT_OS_RELEASE": str(os_release),
                },
            )
            restored = sources.read_text(encoding="utf-8")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("URIs: http://archive.ubuntu.com/ubuntu/", restored)
        self.assertIn("URIs: http://security.ubuntu.com/ubuntu/", restored)
        self.assertIn("Suites: noble noble-updates noble-backports", restored)
        self.assertIn("Suites: noble-security", restored)

    def test_restore_does_not_hide_a_persistent_package_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources = root / "ubuntu.sources"
            template = root / "template.sources"
            sources.write_text("", encoding="utf-8")
            template.write_text(
                "Types: deb\nURIs: http://archive.ubuntu.com/ubuntu/\nSuites: resolute\n",
                encoding="utf-8",
            )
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
                if [[ "${1:-}" == "update" ]]; then
                  exit 0
                fi
                echo "E: Unable to locate package missing-package" >&2
                exit 100
                """,
            )
            completed = self._run(
                root,
                "2",
                "-y",
                "missing-package",
                extra_env={
                    "APT_UBUNTU_SOURCES": str(sources),
                    "APT_UBUNTU_SOURCES_TEMPLATE": str(template),
                },
            )
            restored = sources.read_text(encoding="utf-8")
        self.assertEqual(completed.returncode, 100, completed.stderr)
        self.assertIn("failed after 2 attempts", completed.stderr)
        self.assertIn("Types: deb", restored)

    def test_microsoft_prod_403_is_dropped_and_ubuntu_install_continues(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources_dir = root / "sources.list.d"
            sources_dir.mkdir()
            microsoft = sources_dir / "microsoft-prod.list"
            microsoft.write_text(
                "deb [arch=amd64] https://packages.microsoft.com/ubuntu/24.04/prod noble main\n",
                encoding="utf-8",
            )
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
                if [[ "${1:-}" == "update" ]]; then
                  if compgen -G "${APT_SOURCES_LIST_D}/*microsoft*" > /dev/null; then
                    echo "E: Failed to fetch https://packages.microsoft.com/ubuntu/24.04/prod/dists/noble/InRelease  403  Forbidden" >&2
                    echo "E: The repository 'https://packages.microsoft.com/ubuntu/24.04/prod noble InRelease' is no longer signed." >&2
                    exit 100
                  fi
                  exit 0
                fi
                exit 0
                """,
            )
            completed = self._run(
                root,
                "1",
                "-y",
                "build-essential",
                extra_env={"APT_SOURCES_LIST_D": str(sources_dir)},
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertFalse(microsoft.exists())
        self.assertIn("packages.microsoft.com", completed.stderr)


if __name__ == "__main__":
    unittest.main()
