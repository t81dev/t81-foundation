"""
t81 — Python bindings for T81 Foundation.

The Python bindings provide ternary number and tensor types, a compiler and
VM, structured VM audit events, and raw CanonFS storage. The native T81 CLI
is bundled in the wheel and located by ``t81.cli_path()``.

Quick start
-----------
>>> import t81
>>> t81.compile_and_run("fn main() -> i32 { return 42; }")
42

>>> big = t81.BigInt(123456789)
>>> (big + t81.BigInt(1)).to_int()
123456790

>>> vm = t81.VM()
>>> prog = t81.compile("@axion_verify\\nfn main() -> i32 { return 7; }")
>>> vm.load_program(prog)
>>> vm.run_to_halt()
>>> vm.get_register(2)
7
>>> "Default policy: allow all" in vm.axion_log
True
"""

from __future__ import annotations

import importlib.metadata as _importlib_metadata
import os as _os
from pathlib import Path as _Path
import shutil as _shutil

try:
    __version__ = _importlib_metadata.version("t81")
except _importlib_metadata.PackageNotFoundError:
    __version__ = "4.0.0"

try:
    from ._t81 import (  # noqa: F401  (re-exported as public API)
        # ── Ternary numeric types ─────────────────────────────────────────────
        T81Int,
        BigInt,
        Float,
        Fraction,
        # ── Tensor types ──────────────────────────────────────────────────────
        Tensor1D3,
        Tensor2D33,
        T729DynamicTensor,
        T729IntTensor,
        # ── Compiler pipeline ─────────────────────────────────────────────────
        Program,
        compile,
        compile_and_run,
        # ── Virtual machine ───────────────────────────────────────────────────
        HanoiVM,
        StepLimitExceeded,
        AxionEvent,
        VerdictKind,
        make_interpreter_vm,
        # ── CanonFS content-addressed storage ────────────────────────────────
        ObjectType,
        CanonRef,
        CanonDriver,
        make_in_memory_driver,
        make_persistent_driver,
        # ── v2.1.0 Dual-Rail, Axion Policy, & SHA3-512 primitives ────────────
        sha3_512_hex,
        validate_policy,
        dualrail_pack,
        dualrail_dot,
        dualrail_diff_check,
        dualrail_adapter_apply,
        # ── v2.3.0 M3 Governed Provider & Native Ed25519 DAG primitives ──────
        ProviderGovernor,
        T81VmProvider,
        ControlledProvider,
        ed25519_generate_keypair,
        sign_rfc00d4_payload,
        verify_dag,
    )
    _HAS_NATIVE_EXT = True
    # Friendly alias: `t81.VM()` instead of `t81.make_interpreter_vm()`
    VM = make_interpreter_vm
except ModuleNotFoundError as exc:  # pragma: no cover - pure-Python CLI/dev tree fallback
    if exc.name not in {"_t81", "t81._t81", "ffi.python.t81._t81"}:
        raise
    _HAS_NATIVE_EXT = False


def _is_python_launcher(candidate: _Path) -> bool:
    """Return True for the pip-installed ``t81`` console script that forwards to the CLI."""
    try:
        with candidate.open("rb") as handle:
            head = handle.read(4096)
            if _os.name == "nt":
                size = candidate.stat().st_size
                handle.seek(max(0, size - 4096))
                head = handle.read()
            elif not head.startswith(b"#!"):
                return False
    except OSError:
        return False
    return b"t81.__main__" in head


def cli_path() -> _Path:
    """Return the path to the bundled native ``t81`` CLI binary.

    Resolution order:
      1. ``T81_BIN`` environment variable (explicit override)
      2. Bundled ``t81/bin/t81`` (or ``t81.exe`` on Windows) inside this package
      3. Repository developer build ``<repo>/build/t81`` (if present)
      4. ``t81`` on ``PATH``
    """
    env_bin = _os.environ.get("T81_BIN")
    if env_bin:
        candidate = _Path(env_bin)
        if candidate.is_file():
            return candidate
    exe_name = "t81.exe" if _os.name == "nt" else "t81"
    bundled = _Path(__file__).resolve().parent / "bin" / exe_name
    if bundled.is_file():
        return bundled
    dev_build = _Path(__file__).resolve().parents[3] / "build" / exe_name
    if dev_build.is_file():
        return dev_build
    for entry in _os.environ.get("PATH", "").split(_os.pathsep):
        found = _shutil.which("t81", path=entry) if entry else None
        if found and not _is_python_launcher(_Path(found)):
            return _Path(found)
    raise FileNotFoundError(
        f"Native t81 CLI binary not found at {bundled}, {dev_build}, or on PATH. "
        "Reinstall the t81 wheel or set T81_BIN=/path/to/t81."
    )


from . import eval_compare  # noqa: E402
from .eval_compare import (  # noqa: E402,F401
    CostOutcomeRecord,
    DifficultyRouter,
    compare_providers,
)
from .advisory import (  # noqa: E402,F401
    AdvisoryOutcome,
    AdvisoryProposal,
    AdvisoryProposer,
)
from .mcp_client import McpClient, McpRpcError  # noqa: E402,F401
from . import base81_resolver  # noqa: E402
from .base81_resolver import (  # noqa: E402,F401
    DeterministicResolver,
    ServiceDescriptor,
    ServiceEndpoint,
    derive_base81_service_id,
    is_valid_base81_service_id,
)
from . import crypto_agility  # noqa: E402
from .crypto_agility import (  # noqa: E402,F401
    CryptoEpochPolicy,
    OpenSslPqcBackend,
    SignatureEntry,
    SignatureEnvelope,
)
from . import federated_handoff  # noqa: E402
from .federated_handoff import (  # noqa: E402,F401
    FederatedHandoffVerification,
    create_federated_handoff,
    verify_federated_handoff,
)

_COMMON_EXPORTS = [
    "__version__",
    "cli_path",
    "McpClient",
    "McpRpcError",
    "AdvisoryProposer",
    "AdvisoryProposal",
    "AdvisoryOutcome",
    "eval_compare",
    "CostOutcomeRecord",
    "DifficultyRouter",
    "compare_providers",
    "base81_resolver",
    "DeterministicResolver",
    "ServiceDescriptor",
    "ServiceEndpoint",
    "derive_base81_service_id",
    "is_valid_base81_service_id",
    "crypto_agility",
    "CryptoEpochPolicy",
    "OpenSslPqcBackend",
    "SignatureEntry",
    "SignatureEnvelope",
    "federated_handoff",
    "FederatedHandoffVerification",
    "create_federated_handoff",
    "verify_federated_handoff",
]

if _HAS_NATIVE_EXT:
    __all__ = [
        *_COMMON_EXPORTS,
        # Numeric types
        "T81Int",
        "BigInt",
        "Float",
        "Fraction",
        # Tensors
        "Tensor1D3",
        "Tensor2D33",
        "T729DynamicTensor",
        "T729IntTensor",
        # Compiler
        "Program",
        "compile",
        "compile_and_run",
        # VM
        "VM",
        "HanoiVM",
        "StepLimitExceeded",
        "AxionEvent",
        "VerdictKind",
        "make_interpreter_vm",
        # CanonFS
        "ObjectType",
        "CanonRef",
        "CanonDriver",
        "make_in_memory_driver",
        "make_persistent_driver",
        # v2.1.0 Primitives
        "sha3_512_hex",
        "validate_policy",
        "dualrail_pack",
        "dualrail_dot",
        "dualrail_diff_check",
        "dualrail_adapter_apply",
        # v2.3.0 M3 Provider & Ed25519
        "ProviderGovernor",
        "T81VmProvider",
        "ControlledProvider",
        "ed25519_generate_keypair",
        "sign_rfc00d4_payload",
        "verify_dag",
    ]
else:
    __all__ = list(_COMMON_EXPORTS)
