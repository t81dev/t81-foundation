# TernaryOS Output and Governance Contract (v1, experimental)

**Status:** Experimental. This contract describes what `t81 ternaryos` and `t81 enclave run` do today. It is not listed in `docs/governance/SUBSTRATE_CONTRACTS.json` and is not covered by `PUBLIC_API_LOCK.json`. TernaryOS is a research surface and makes no claim of general-purpose OS readiness.

The JSON Schemas in this directory are the normative description of each output. `tests/python/test_ternaryos_cli.py` validates every result it receives against them, and `tests/qemu/test_boot_to_receipt_contract.py` validates results from a real QEMU guest.

## Output schemas

| `schema` value | File | Producer |
| :--- | :--- | :--- |
| `t81.ternaryos-shell.v1` | [`shell.schema.json`](shell.schema.json) | `t81 ternaryos shell`, MCP `t81.ternaryos_shell` |
| `t81.ternaryos-guest.v1` | [`guest.schema.json`](guest.schema.json) | `t81 ternaryos guest` |
| `t81.enclave-run.v1` | [`enclave.schema.json`](enclave.schema.json) | `t81 enclave run` |
| `t81.ternaryos-receipt.v1` | [`receipt.schema.json`](receipt.schema.json) | Program runs in the shell, guest, and enclave |
| `t81.ternaryos-commands.v1` | [`commands.schema.json`](commands.schema.json) | `t81 ternaryos commands`, MCP `t81.ternaryos_commands` |
| `t81.ternaryos-store.v1` | [`store.schema.json`](store.schema.json) | `t81 ternaryos store` |
| `t81.ternaryos-image.v1` | [`image.schema.json`](image.schema.json) | `t81 ternaryos image` |
| `t81.ternaryos-verify.v1` | [`verify.schema.json`](verify.schema.json) | `t81 ternaryos verify` |
| `t81.ternaryos-error.v1` | [`error.schema.json`](error.schema.json) | Unknown `t81 ternaryos` action or internal error |

Shared definitions live in [`common.schema.json`](common.schema.json). Digests are written as `sha3-512:` followed by 128 lowercase hex digits.

### Failures

When a request fails before it produces a result, the output keeps the action's `schema` and contains `ok: false`, a `code` beginning with `ERR_`, an `error` message, and an optional `rule` naming the policy rule involved. The process exits with `1`, or with `2` when the guest could not be run or did not behave as expected.

A completed shell or guest batch reports `ok: false` and `exit_code: 1` when any command failed. `exit <n>` ends the batch and sets `exit_code` to `n` when `n` is nonzero. A batch with `ok: false` also has a top-level `code`:

- In the shell, `code` is the `code` of the first failed command.
- In the guest, `code` is `ERR_GUEST_<STATUS>` for the first failed command, or `ERR_GUEST_MISMATCH` when a guest result disagrees with the host.
- A nonzero `exit <n>` with no other failure gives `ERR_EXIT`.

The Python module `t81.ternaryos` adds an `exit_code` field to every result it returns. Validate the CLI output itself against these schemas.

### Shell results

Each entry in `results` has `seq`, `command`, `ok`, `code`, `trit`, `message`, `data`, and an optional `rule`.

- `trit` is `+1` for success, `0` for a deferred policy decision, and `-1` for any other failure.
- `code` is `OK` on success and an `ERR_` code otherwise.
- `data` is an object whose fields depend on the command. `run` and `service start` include `execution` and `receipt`. A failed `compile` includes `diagnostics`, a list of `{file, line, column, message}` entries parsed from the compiler output.

A batch holds at most 256 commands. It stops at the first failure unless `--keep-going` is set. Once its results exceed 4 MiB, the next command fails with `ERR_TOO_LARGE` and the batch ends.

### Executions

An execution has `ok`, `status`, `steps`, `register_2`, and `output`. `status` is `None` when the program halted normally, `StepLimit` when it used up its instruction budget, and `OutputLimit` when it printed more than allowed. A host run may print 1024 lines in 64 KiB. Host executions also carry `execution_sha3_512` and may carry `detail`.

## Program inputs

A T81Lang `main` may declare `i32`, `bool`, and `T81String` parameters. Pass one value for each parameter, in declaration order:

| Surface | Form |
| :--- | :--- |
| Shell | `run <ref> <inputs...>`, `service start <id> <inputs...>` |
| Guest | `run <name> <inputs...>` |
| Store | `--input <name>=<value>`, repeated |
| Enclave | `--input <value>`, repeated |

- `i32` values are decimal integers in the 32-bit range. `bool` values are `true` or `false`. `T81String` values are at most 1024 bytes and cannot begin with `std.`.
- A missing, extra, or malformed value fails with `ERR_INPUT`.
- The shell remembers the parameters of programs it compiled. A `.tisc` file loaded from disk has no recorded parameters, so inputs need T81Lang source or a program compiled in a session.
- The host binds inputs by adding instructions that push the values before `main` is called. `program_sha3_512` and `require-prog-sha3-512` refer to the program before binding.
- Receipts record the values in `inputs`. Shell and enclave receipts also record `bound_program_sha3_512`, the digest of the bound program, and `execution_sha3_512` is computed from that digest.
- Guest inputs are bound before boot, so each program takes one set of values per guest run, and a program with parameters needs its values whenever it is loaded. Guest values cannot contain spaces.
- A deny or defer rule for `run <program>` also applies when inputs are given.

## Receipts

A receipt has `kind`, `signature`, `body`, and `receipt_sha3_512`.

| `kind` | Records |
| :--- | :--- |
| `hosted-run` | A shell run: program, policy, principal, tier, budget, and execution |
| `guest-shell` | A guest batch: policy, EFI image, store image, command results, and executions |
| `enclave-run` | An enclave run: program, policy, host execution, and either the guest execution or the reason the guest was skipped |

`receipt_sha3_512` is the SHA3-512 of `kind`, a newline, and the canonical JSON form of `body`. The canonical form sorts object keys by byte order, uses no whitespace, and writes non-ASCII characters as UTF-8. In Python this is `json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)`.

`signature` is always `unsigned`. A matching digest shows that the body has not changed since the digest was computed. Anyone can recompute it, so it does not establish who produced the receipt or whether its contents are true.

## Policy

Policy is an Axion `.apl` file. Control directives use `(require-axion-event (reason "<key>:<value>"))`. They are removed before a program runs in T81VM, and the remaining clauses are applied to that run. Without `--policy`, the shell, guest, and store use `(policy (tier 1) (max-instructions 100000) (require-axion-event (reason "enforcement-mode:fail-closed")))`. `t81 enclave run` requires `--policy`. A guest or store built with `--session` uses that session's policy.

| Directive | Effect |
| :--- | :--- |
| `allow-cmd`, `defer-cmd`, `deny-cmd` | Gate commands by glob |
| `allow-path`, `defer-path`, `deny-path` | Gate workspace and payload paths by glob |
| `require-prog-sha3-512` | Allow only the listed program digests |
| `ternaryos-grant:<cap>` | Add a capability for agents |
| `ternaryos-deny:<cap>` | Remove a capability for every principal |
| `ternaryos-max-tier:<1-5>` | Cap the session tier |
| `ternaryos-agent:<id>` | Admit only the listed agent ids to the shell |

- Deny wins over defer, and defer wins over allow. When any `allow-cmd` or `allow-path` rule exists, an unmatched command or path is denied.
- `help` and `exit` remain available in the shell unless a rule names them.
- Equivalent spellings of a command, such as `run main`, `run @main`, and `canonfs run main`, are checked together.
- Unknown `ternaryos-*` directives and unknown capabilities are rejected.
- `max-instructions` defaults to 100000 and is capped at 1000000. `max-stack` is capped at 256.
- Gating is always enforced, whatever `enforcement-mode` the policy declares.
- Programs that use FFI opcodes or carry their own policy clauses other than `tier` and `loop` are refused.

## Principals and capabilities

The capabilities are `read`, `write`, `run`, `export`, `remove`, `service`, and `elevate`. An `agent` starts with `read`, `write`, and `run`. An `operator` starts with all of them. The launcher declares the principal and agent id, which `principal.identity` reports as `declared_by_launcher`.

A `--session` directory keeps state between batches and stays bound to its policy, principal, and agent id. One batch at a time holds an operating-system lock on the session's `.lock` file, and a concurrent batch fails with `ERR_SESSION_BUSY`.

A session holds up to 512 user objects in CanonFS. Receipts and checkpoints are stored separately in `internal/`, and only the newest 64 receipts and 16 checkpoints are kept. Export a receipt to keep it longer.

## Tier budget

Sessions start at the maximum tier. The instruction budget for a run is `max_instructions * tier / max_tier`, rounded down, with a minimum of 1. The host shell and the guest use the same calculation.

- In the shell, raising the tier needs `elevate`. Lowering it does not.
- In the guest, a `tier <n>` command that raises the tier is refused when the policy denies `elevate`. Lowering it is allowed.
- Each guest execution reports the `budget` it ran under.

## Guest execution

The guest is the AArch64 slice6 image booted by QEMU through EDK2. Its interpreter, `runtime/kernel/axion/shell/tisc_subset.hpp`, runs in EL1 and supports a subset of TISC v1.9.0: integers, booleans, string literals, `Option`, and `Result`. Tensors, floats, fractions, and string concatenation are outside it.

| Limit | Value |
| :--- | :--- |
| Programs per store | 4 |
| Instructions per program | 1024 |
| Stack words | 256 |
| Printed values per run | 64 |
| `Option` and `Result` values per run | 256 |
| String literals | 64 literals in a 4096-byte table |
| Guest script | 8 KiB, 1 to 255 printable ASCII characters per command |

The host runs each program twice in T81VM and requires both runs to agree. It then runs the subset interpreter on the host and requires the same `status`, `steps`, `register_2`, and `output`. After the guest runs, its result must match the host's again. `tests/cpp/ternaryos_subset_differential_test.cpp` compares the two interpreters on generated programs.

With `--session <dir>`, `guest` and `store` read each `--program` from that host session by object name or `obj:` ref. The session's policy applies, and a different `--policy` fails with `ERR_SESSION_POLICY`.

A governed guest exposes only the programs in its store. It does not list or run the built-in native fixtures and skips their boot probes. A `--base-store` image that contains `T81X` or `T81M` fixtures is refused with `ERR_STORE`. A `run` that reports success without a matching execution is marked `failed`. The guest has no compiler, so `compile` is refused.

Before boot, the host sets the EDK2 `Timeout` variable to zero in its private copy of the variable store. Unrecognized variable store layouts are left unchanged.

`t81 enclave run --dry-run` runs a resolved payload in T81VM and reports `guest_supported`, with `guest_unsupported_reason` when the guest cannot run it.

`t81 enclave run` fails when the guest cannot run the payload or disagrees with T81VM. `--allow-host-exec` permits a host-only run when the payload is outside the guest subset, and the receipt records why.

## MCP

`t81 mcp serve --ternaryos-policy <apl> [--ternaryos-agent <id>]` adds `t81.ternaryos_commands` and `t81.ternaryos_shell`. The default 17-tool server does not expose them. `t81 mcp init --ternaryos` creates a starter `ternaryos.apl` and prints a client config that includes this flag.

The shell tool always runs as an agent. Named sessions are stored under `.t81_ternaryos/` in the first root. At most 32 named sessions can be created. The server reads the policy once at startup, and the other MCP tools cannot write to that policy file or to `.t81_ternaryos/`. `t81.tx_begin` refuses those paths as single or grouped targets.
