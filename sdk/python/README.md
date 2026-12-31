# T81 Python SDK

T81 provides a T81Lang compiler and VM, ternary numbers and tensors, read-only
VM audit events, CanonFS content-addressed storage, and a client for the native
MCP control plane from Python. It is an experimental systems research project.

The current release is `t81==4.1.0` and supports CPython 3.9–3.14.

```sh
python -m pip install t81==4.1.0
```

The wheel includes the compiled `_t81` extension. A source checkout with
`-DT81_BUILD_PYTHON_BINDINGS=OFF` can still import `t81.McpClient` and the
other pure-Python modules. `t81.BigInt`, `t81.compile_and_run`, and
`t81.examples.stranger_proof` need the wheel or a rebuild with
`-DT81_BUILD_PYTHON_BINDINGS=ON`. Check `t81._HAS_NATIVE_EXT` before using
those APIs.

```python
import t81

assert t81.compile_and_run("fn main() -> i32 { return 42; }") == 42
```

## Save a fixture and recover it in another process

Write a byte fixture with Python. Keep the printed digest and the store path.

```python
from pathlib import Path
import shlex

import t81

store = str(Path("fixture-store").resolve())
driver = t81.make_persistent_driver(store)
ref = driver.write_object(t81.ObjectType.RawBlock, b"123\n")
print(ref.hex())
print(shlex.join(["t81", "canonfs", "verify", ref.to_cli_handle(), "--canonfs-root", store]))
print(shlex.join(["t81", "canonfs", "get", ref.to_cli_handle(), "--canonfs-root", store]))
```

In a fresh Python process started from the same directory, recover the bytes
using the printed hex digest.

```python
from pathlib import Path

import t81

store = str(Path("fixture-store").resolve())
ref = t81.CanonRef.from_hex(input("Saved digest: ").strip())
assert t81.make_persistent_driver(store).read_object_bytes(ref) == b"123\n"
```

The wheel bundles the native `t81` CLI at `t81.cli_path()`. Wheels built from
`main` also install a `t81` command, and `python -m t81` runs the same CLI. With
the `4.0.0` wheel on PyPI, replace the leading `t81` in the printed `verify` and
`get` commands with that path. The CLI reads
the original store and `get` writes the original bytes to stdout.

## MCP control plane

`t81.McpClient` starts `t81 mcp serve` and exposes the 17 native MCP tools.
Pass `ternaryos_policy="ternaryos.apl"` to start the opt-in TernaryOS tools.

```python
import t81

with t81.McpClient(".") as client:
    boot = client.session_bootstrap(".")
    pre = client.policy_preflight("axion_root.apl", ["src/app.py"])
    summary = client.receipt_inspect()
```

Create a starter policy first with `t81 mcp init --root .`.

## Modules

| Module | Purpose |
| :--- | :--- |
| `t81.__main__` | `t81` command and `python -m t81`, which run the bundled native CLI |
| `t81.mcp_client` | `McpClient` for the native MCP server |
| `t81.advisory` | `AdvisoryProposer` for advisory proposals behind the deterministic control plane |
| `t81.eval_compare` | Cost-to-outcome comparison (`compare_providers`, `DifficultyRouter`) |
| `t81.inspector` | Offline receipt and ledger inspection (`t81-inspect`) |
| `t81.ternaryos` | Experimental TernaryOS shell, guest, store, and enclave runs |
| `t81.base81_resolver` | Draft RFC-00D0 Base-81 service descriptor seed |
| `t81.crypto_agility` | Draft RFC-00D4-PQC signature envelopes and crypto-epoch policy |
| `t81.federated_handoff` | Offline-verifiable federated handoff bundles |
| `t81.discrete_process` | Pure-Python Dual-Rail `(P, N)` integer accumulation reference |
| `t81.tisc_codegen` | Experimental TISC graph compiler |
| `t81.examples.stranger_proof` | End-to-end proof (`t81-stranger-proof`) |

The native bindings also provide `sha3_512_hex`, `validate_policy`, Dual-Rail
helpers, `ProviderGovernor`, `sign_rfc00d4_payload`, and `verify_dag`.

## Execution limits and audit events

`VM.run_to_halt()` and `compile_and_run()` raise `t81.StepLimitExceeded` when
their step budget expires before the VM halts. An explicit VM can resume from
where it stopped. Use `vm.halted` to check its state. After a successful run,
`vm.axion_events` provides read-only snapshots with the opcode, program
counter, verdict, reason, and reason code. `vm.axion_log` still provides reason
strings. These events describe the VM run under its configured policy.

- [Native CLI installation](https://github.com/t81dev/t81-foundation/blob/main/docs/user-guide/quickstart/INSTALL.md)
- [Python decision-table quickstart](https://github.com/t81dev/t81-foundation/blob/main/docs/user-guide/quickstart/PYTHON_SDK_QUICKSTART.md)
- [Agent sidecar quickstart](https://github.com/t81dev/t81-foundation/blob/main/docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md)
- [Project repository](https://github.com/t81dev/t81-foundation)
