"""Offline checks for the tiny Hugging Face example and local resolve-hf intake."""

from __future__ import annotations

import argparse
import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = REPO_ROOT / "examples/ai-and-inference/model-load-canonfs/run_real_hf_tiny_model.sh"
FIXTURE = REPO_ROOT / "tests/fixtures/hf-local-intake"


def run(
    args: list[str],
    *,
    env: dict[str, str] | None = None,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=cwd or REPO_ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )


def write_stub_hf(path: Path, marker: Path, *, copy_from: Path | None = None) -> None:
    if copy_from is None:
        body = (
            "#!/usr/bin/env bash\n"
            f'printf invoked >> "{marker}"\n'
            "exit 99\n"
        )
    else:
        body = (
            "#!/usr/bin/env bash\n"
            f'printf invoked >> "{marker}"\n'
            "local_dir=\"\"\n"
            "while [[ $# -gt 0 ]]; do\n"
            "  if [[ \"$1\" == \"--local-dir\" ]]; then\n"
            "    local_dir=\"$2\"\n"
            "    shift 2\n"
            "    continue\n"
            "  fi\n"
            "  shift\n"
            "done\n"
            "if [[ -z \"$local_dir\" ]]; then\n"
            "  echo 'stub hf: missing --local-dir' >&2\n"
            "  exit 2\n"
            "fi\n"
            "mkdir -p \"$local_dir\"\n"
            f'cp "{copy_from}/model.safetensors" "$local_dir/model.safetensors"\n'
            f'cp "{copy_from}/config.json" "$local_dir/config.json"\n'
            f'cp "{copy_from}/tokenizer.json" "$local_dir/tokenizer.json"\n'
        )
    path.write_text(body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def field(stdout: str, name: str) -> str:
    prefix = f"{name}="
    matches = [line[len(prefix) :] for line in stdout.splitlines() if line.startswith(prefix)]
    if not matches:
        raise AssertionError(f"missing {name} in example output")
    return matches[-1]


def assert_companions_beside_import(stdout: str) -> None:
    imported = Path(field(stdout, "IMPORTED_MODEL"))
    if not imported.is_file():
        raise AssertionError(f"imported model missing: {imported}")
    sibling_dir = imported.parent
    if not (sibling_dir / "config.json").is_file():
        raise AssertionError(f"config.json missing beside imported model in {sibling_dir}")
    if not (sibling_dir / "tokenizer.json").is_file():
        raise AssertionError(f"tokenizer.json missing beside imported model in {sibling_dir}")
    if field(stdout, "HAS_CONFIG_JSON") != "true" or field(stdout, "HAS_TOKENIZER_JSON") != "true":
        raise AssertionError("example did not report companions beside the imported model")
    if Path(field(stdout, "INFERENCE_MODEL_FILE")).resolve() != imported.resolve():
        raise AssertionError("inference model file should be the imported artifact with companions")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--t81-bin", type=Path, required=True)
    parser.add_argument("--bash", type=Path, required=True)
    args = parser.parse_args()
    t81_bin = args.t81_bin.resolve()
    bash = args.bash.resolve()

    if not t81_bin.is_file():
        print(f"missing t81 binary: {t81_bin}", file=sys.stderr)
        return 1
    if not FIXTURE.joinpath("model.safetensors").is_file():
        print(f"missing offline fixture: {FIXTURE}", file=sys.stderr)
        return 1

    script_text = EXAMPLE.read_text(encoding="utf-8")
    if "model resolve-hf" not in script_text:
        print("example script does not call t81 model resolve-hf", file=sys.stderr)
        return 1
    if 'allow_download="${T81_HF_DOWNLOAD:-0}"' not in script_text:
        print("example script does not keep download opt-in", file=sys.stderr)
        return 1
    if "next_commands.weights_import" not in script_text:
        print("example script does not avoid the CWD weights_import next command", file=sys.stderr)
        return 1

    env = os.environ.copy()
    env["T81_BIN"] = str(t81_bin)
    env.pop("T81_HF_DOWNLOAD", None)
    env["MODEL_DIR"] = str(FIXTURE)

    resolved = run(
        [str(t81_bin), "model", "resolve-hf", "--local-dir", str(FIXTURE), "--json"],
        env=env,
    )
    if resolved.returncode != 0:
        print(resolved.stdout, resolved.stderr, file=sys.stderr)
        return 1
    payload = json.loads(resolved.stdout)
    if payload.get("ok") is not True or payload.get("network") is not False:
        print("resolve-hf fixture result was not a local success", file=sys.stderr)
        return 1
    if payload.get("weight", {}).get("format") != "safetensors":
        print("fixture did not resolve as safetensors", file=sys.stderr)
        return 1
    imported = run(
        [
            str(t81_bin),
            "weights",
            "import",
            str(FIXTURE / "model.safetensors"),
            "-o",
            str(Path(tempfile.gettempdir()) / "t81-hf-fixture-check.t81w"),
        ],
        env=env,
    )
    if imported.returncode != 0:
        print(imported.stdout, imported.stderr, file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix="t81-hf-example-") as scratch:
        scratch_path = Path(scratch)
        marker = scratch_path / "hf-invoked"
        stub = scratch_path / "hf-stub"
        write_stub_hf(stub, marker)
        env["HF_BIN"] = str(stub)

        example = run([str(bash), str(EXAMPLE)], env=env)
        if example.returncode != 0:
            print(example.stdout, example.stderr, file=sys.stderr)
            return 1
        if marker.exists():
            print("default example invoked hf download", file=sys.stderr)
            return 1
        if '"network": false' not in example.stdout:
            print("example resolve-hf output did not stay local", file=sys.stderr)
            return 1
        try:
            assert_companions_beside_import(example.stdout)
        except AssertionError as exc:
            print(str(exc), file=sys.stderr)
            print(example.stdout, file=sys.stderr)
            return 1
        if "SKIP_CANONFS_PROBE=" not in example.stdout:
            print("fixture path should skip the llama CanonFS/reference-VM probe", file=sys.stderr)
            return 1
        if "[ALLOW]" in example.stdout:
            print("fixture path unexpectedly ran the llama CanonFS probe", file=sys.stderr)
            return 1
        if (FIXTURE / "model.t81w").exists():
            print("example wrote an imported model into the checked-in fixture", file=sys.stderr)
            return 1

        missing_dir = scratch_path / "missing-local-dir"
        missing_env = env.copy()
        missing_env["MODEL_DIR"] = str(missing_dir)
        missing = run([str(bash), str(EXAMPLE)], env=missing_env)
        if missing.returncode == 0:
            print("missing local dir unexpectedly succeeded", file=sys.stderr)
            return 1
        if marker.exists():
            print("missing local dir invoked hf download", file=sys.stderr)
            return 1
        combined = missing.stdout + missing.stderr
        if "hf download" not in combined or "T81 does not download" not in combined:
            print("missing local dir did not document operator-side download", file=sys.stderr)
            return 1

        operator_dir = scratch_path / "operator-local-dir"
        download_marker = scratch_path / "hf-download-invoked"
        download_stub = scratch_path / "hf-download-stub"
        write_stub_hf(download_stub, download_marker, copy_from=FIXTURE)
        download_env = env.copy()
        download_env["HF_BIN"] = str(download_stub)
        download_env["MODEL_DIR"] = str(operator_dir)
        download_env["T81_HF_DOWNLOAD"] = "1"
        downloaded = run([str(bash), str(EXAMPLE)], env=download_env)
        if downloaded.returncode != 0:
            print(downloaded.stdout, downloaded.stderr, file=sys.stderr)
            return 1
        if not download_marker.exists():
            print("opt-in operator download did not invoke hf", file=sys.stderr)
            return 1
        if '"source": "local-dir"' not in downloaded.stdout:
            print("opt-in download did not resolve the local directory", file=sys.stderr)
            return 1
        try:
            assert_companions_beside_import(downloaded.stdout)
        except AssertionError as exc:
            print(str(exc), file=sys.stderr)
            print(downloaded.stdout, file=sys.stderr)
            return 1

        cwd_import = scratch_path / "cwd-import"
        cwd_import.mkdir()
        naive = run(
            [
                str(t81_bin),
                "weights",
                "import",
                str(FIXTURE / "model.safetensors"),
                "-o",
                "model.t81w",
            ],
            env=env,
            cwd=cwd_import,
        )
        if naive.returncode != 0:
            print(naive.stdout, naive.stderr, file=sys.stderr)
            return 1
        if (cwd_import / "tokenizer.json").exists() or (cwd_import / "config.json").exists():
            print("naive CWD import unexpectedly copied companions", file=sys.stderr)
            return 1

    print("hf local example offline checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
