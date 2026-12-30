"""Python access to the experimental TernaryOS CLI (``t81 ternaryos`` and ``t81 enclave``).

Every call returns the decoded JSON result with an ``exit_code`` field. Failures
are reported in that result (``ok`` is false) and do not raise.

    from t81 import ternaryos

    # With root set, a relative session path is resolved inside root.
    session = ternaryos.Session("session", policy="policy.apl", root="work")
    result = session.run("import main.t81", "compile main.t81", "run main.tisc")
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import tempfile
from typing import Any, Iterable, Mapping, Optional, Sequence, Union

import t81

PathLike = Union[str, Path]
Programs = Union[Mapping[str, PathLike], Iterable[PathLike]]


def _call(args: Sequence[str], *, cli_bin: Optional[PathLike] = None,
          stdin: Optional[str] = None, timeout: Optional[float] = None) -> dict[str, Any]:
    cli = Path(cli_bin) if cli_bin is not None else t81.cli_path()
    proc = subprocess.run([str(cli), *args, "--json"], input=stdin, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=timeout,
                          check=False)
    stdout = proc.stdout.strip()
    try:
        data = json.loads(stdout)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        data = {"ok": False,
                "error": proc.stderr.strip() or stdout or f"t81 exited with {proc.returncode}"}
    data.setdefault("exit_code", proc.returncode)
    return data


def _opts(**values: Any) -> list[str]:
    out: list[str] = []
    for key, value in values.items():
        flag = "--" + key.replace("_", "-")
        if value is None or value is False:
            continue
        if value is True:
            out.append(flag)
        else:
            out.extend([flag, str(value)])
    return out


def _programs(programs: Optional[Programs]) -> list[str]:
    if programs is None:
        return []
    if isinstance(programs, (str, Path)):
        programs = [programs]
    if isinstance(programs, Mapping):
        specs = [f"{name}={path}" for name, path in programs.items()]
    else:
        specs = [str(path) for path in programs]
    return [arg for spec in specs for arg in ("--program", spec)]


Input = Union[int, bool, str]


def _value(value: Input) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _script(commands: Iterable[str]) -> str:
    if isinstance(commands, str):
        commands = [commands]
    lines = list(commands)
    if any("\n" in line or "\r" in line for line in lines):
        raise ValueError("each command must be a single line")
    return "\n".join(lines) + "\n"


def commands(*, cli_bin: Optional[PathLike] = None) -> dict[str, Any]:
    """List the shell commands and the capability each one needs."""
    return _call(["ternaryos", "commands"], cli_bin=cli_bin)


def shell(cmds: Iterable[str], *, session: Optional[PathLike] = None,
          policy: Optional[PathLike] = None, root: Optional[PathLike] = None,
          principal: Optional[str] = None, agent_id: Optional[str] = None,
          keep_going: bool = False, out: Optional[PathLike] = None,
          cli_bin: Optional[PathLike] = None) -> dict[str, Any]:
    """Run commands in the governed host shell."""
    args = ["ternaryos", "shell", "--script", "-", *_opts(
        session=session, policy=policy, root=root, principal=principal, agent_id=agent_id,
        keep_going=keep_going, out=out)]
    return _call(args, cli_bin=cli_bin, stdin=_script(cmds))


class Session:
    """A persistent host shell session stored in a directory."""

    def __init__(self, path: PathLike, *, policy: Optional[PathLike] = None,
                 root: Optional[PathLike] = None, principal: Optional[str] = None,
                 agent_id: Optional[str] = None, cli_bin: Optional[PathLike] = None) -> None:
        self.path = Path(path)
        self._kwargs: dict[str, Any] = dict(policy=policy, root=root, principal=principal,
                                            agent_id=agent_id, cli_bin=cli_bin)

    def run(self, *cmds: str, keep_going: bool = False) -> dict[str, Any]:
        return shell(cmds, session=self.path, keep_going=keep_going, **self._kwargs)

    @property
    def directory(self) -> Path:
        """The session directory, resolved against root when one was given."""
        root = self._kwargs["root"]
        return Path(root) / self.path if root is not None else self.path


SessionRef = Union[PathLike, Session]


def _session(session: Optional[SessionRef]) -> Optional[PathLike]:
    return session.directory if isinstance(session, Session) else session


def guest(cmds: Iterable[str], *, programs: Optional[Programs] = None,
          session: Optional[SessionRef] = None,
          policy: Optional[PathLike] = None, efi: Optional[PathLike] = None,
          qemu: Optional[PathLike] = None, firmware: Optional[PathLike] = None,
          firmware_vars: Optional[PathLike] = None, timeout: int = 60,
          base_store: Optional[PathLike] = None, log: Optional[PathLike] = None,
          out: Optional[PathLike] = None, cli_bin: Optional[PathLike] = None) -> dict[str, Any]:
    """Boot the QEMU guest, run commands, and power off.

    With ``session``, programs name objects stored in that host session.
    """
    args = ["ternaryos", "guest", "--script", "-", *_programs(programs), *_opts(
        session=_session(session), policy=policy, efi=efi, qemu=qemu, firmware=firmware, firmware_vars=firmware_vars,
        timeout=timeout, base_store=base_store, log=log, out=out)]
    return _call(args, cli_bin=cli_bin, stdin=_script(cmds), timeout=timeout + 60)


def store(programs: Programs, out: PathLike, *, session: Optional[SessionRef] = None,
          inputs: Optional[Mapping[str, Sequence[Input]]] = None,
          policy: Optional[PathLike] = None,
          base_store: Optional[PathLike] = None, autorun: bool = False,
          cli_bin: Optional[PathLike] = None) -> dict[str, Any]:
    """Build a guest program store image.

    ``inputs`` maps a guest program name to the values for its ``main`` parameters.
    """
    bound = [arg for name, values in (inputs or {}).items() for value in values
             for arg in ("--input", f"{name}={_value(value)}")]
    args = ["ternaryos", "store", *_programs(programs), *bound, *_opts(
        out=out, session=_session(session), policy=policy, base_store=base_store,
        autorun=autorun)]
    return _call(args, cli_bin=cli_bin)


def image(out: PathLike, *, efi: Optional[PathLike] = None,
          cli_bin: Optional[PathLike] = None) -> dict[str, Any]:
    """Build a bootable guest disk image."""
    return _call(["ternaryos", "image", *_opts(out=out, efi=efi)], cli_bin=cli_bin)


def verify(receipt: Union[PathLike, Mapping[str, Any]], *,
           cli_bin: Optional[PathLike] = None) -> dict[str, Any]:
    """Check the digest of an unsigned TernaryOS receipt."""
    if not isinstance(receipt, Mapping):
        return _call(["ternaryos", "verify", str(receipt)], cli_bin=cli_bin)
    with tempfile.TemporaryDirectory(prefix="t81-receipt-") as tmp:
        path = Path(tmp) / "receipt.json"
        path.write_text(json.dumps(receipt), encoding="utf-8")
        return _call(["ternaryos", "verify", str(path)], cli_bin=cli_bin)


def enclave_run(payload: PathLike, policy: PathLike, *,
                inputs: Optional[Sequence[Input]] = None, efi: Optional[PathLike] = None,
                qemu: Optional[PathLike] = None, firmware: Optional[PathLike] = None,
                firmware_vars: Optional[PathLike] = None, timeout: int = 60,
                canonfs_root: Optional[PathLike] = None, dry_run: bool = False,
                allow_host_exec: bool = False, log: Optional[PathLike] = None,
                out: Optional[PathLike] = None,
                cli_bin: Optional[PathLike] = None) -> dict[str, Any]:
    """Run a payload under policy in T81VM and the QEMU guest."""
    bound = [arg for value in inputs or () for arg in ("--input", _value(value))]
    args = ["enclave", "run", *bound, *_opts(
        payload=payload, policy=policy, efi=efi, qemu=qemu, firmware=firmware,
        firmware_vars=firmware_vars, timeout=timeout, canonfs_root=canonfs_root,
        dry_run=dry_run, allow_host_exec=allow_host_exec, log=log, out=out)]
    return _call(args, cli_bin=cli_bin, timeout=timeout + 60)
