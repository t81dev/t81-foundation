# Pre-Commit Gate Demo: Isolated Commit, TISC Gate, Offline Receipt

A scripted, repeatable walkthrough of what `t81 mcp serve` does at the commit boundary today. It uses existing primitives only: isolated transactions, auto-abort on deny, the SHA3-512 allowlist in an immutable `axion_root.apl`, the TISC subgraph gate inside `t81.tx_commit`, Ed25519 commit receipts, and `t81 receipt export`.

The driver is a plain JSON-RPC client (modeled on `examples/agent-handoff/`). Any MCP client, including an LLM agent in Cursor, talks to the same `t81 mcp serve` endpoint. No LLM is involved here, so runs are deterministic.

Status: mechanism demonstrated, not a comparative result. See "Claims allowed and not allowed".

## Run it

```bash
cmake --build build --target t81 -j4                      # or set T81_BIN / install the t81 wheel
python3 examples/pre-commit-gate-demo/drive_demo.py --out build/gate-demo-out
python3 -m unittest examples/pre-commit-gate-demo/test_demo.py -v
```

`--out` keeps the offline handoff set: `forensic_bundle/`, `artifact/release_manifest.json`, `gate_evidence.json`, `evidence.json`, plus a one-byte-flipped copy `forensic_bundle_tampered/`. `--json` prints machine-readable evidence only.

Offline verification on another machine needs only `forensic_bundle/` (and optionally `artifact/` and `gate_evidence.json`):

```bash
# Any Python with the t81 wheel (native Ed25519 verify_dag), run from a repo checkout:
python ffi/python/t81/examples/stranger_proof.py --verify-bundle forensic_bundle

# Demo verifier: adds artifact and gate bindings. Uses t81.verify_dag if installed, else OpenSSL 3 Ed25519.
python3 examples/pre-commit-gate-demo/drive_demo.py --verify-bundle forensic_bundle \
    --artifact artifact/release_manifest.json --gate-evidence gate_evidence.json
```

## Beat sheet (as implemented)

| Time | Act | What runs | What the screen shows |
|---|---|---|---|
| 0:00-0:10 | Setup | `t81 mcp serve --root`, `0444` `axion_root.apl` whose `allowed-tensor-hashes` holds only the approved candidate's SHA3-512 | live target digest, policy mode, allowlisted digest, TISC verdicts for the valid and invalid programs |
| 0:10-0:20 | Act 1a | `tx_begin(isolated)`, stage unapproved bytes, `tx_commit(auto_abort_on_deny)` | `ERR_POLICY_HASH_DENIED`, `trit=-1`, `auto_aborted=true`, unsigned deny JSON, live digest unchanged |
| 0:20-0:28 | Act 1b | same, but allowlisted bytes plus a TISC subgraph with `AxVerify` omitted | `ERR_VM_VERIFY_FAILED` (`REJECT_UNVERIFIED_POLICY`), auto-abort, live digest unchanged |
| 0:28-0:45 | Act 2 | allowlisted bytes plus a valid TISC subgraph; then `t81 receipt export` | `trit=+1`, `repeat_sha3_identical=true`, atomic publish, sealed Ed25519 receipt, bundle on disk |
| 0:45-1:00 | Act 3 | offline verification, then one flipped byte | `PASS`, then `FAIL` with `ERR_MANIFEST_DIGEST_MISMATCH` and `ERR_RECEIPT_VERIFY_FAILED` |

Gate order inside `tx_commit` (`tools/cli/core/mcp_server.cpp`): artifact digest vs allowlist, then static TISC verification (`verify_tisc_subgraph`), then two runs of T81VM under the Axion policy engine whose execution receipts must be identical with zero Dual-Rail fallback. Only then is the staged file published and the receipt sealed.

## What each result proves, exactly

- Acts 1a/1b: with `isolated=true` the agent writes to a staging path, and the deny branch of `tx_commit` only removes the staging and backup files; it does not rewrite the live target. The tests check that the live file's SHA3-512 is unchanged and that no `.stage`/`.bak` files remain. A digest comparison cannot show that the file was never opened; that part rests on reading the deny branch in `tools/cli/core/mcp_server.cpp`.
- Act 2: `commit_receipt = SHA3-512(before | after | agent_id | vm_execution_receipt)`, and `commit_receipt` is a signed field. The VM receipt is therefore bound into the signature transitively. It is not a separate field of the signed payload.
- Act 3 binding checks (demo verifier, optional): artifact bytes must hash to the signed `state_c_ref`; the sidecar `gate_evidence.json` must reproduce the signed `commit_receipt`; the signed policy digest may be pinned. The sidecar is unsigned. Its only integrity is that a forged value cannot reproduce the signed hash.

## Claims allowed and not allowed

Allowed (each is backed by `test_demo.py` or a retained raw record):
- On a denied isolated commit, in-binary gating prevented any write to the live path, and the deny response is unsigned JSON with a stable error code.
- A committed change carries an Ed25519-signed receipt that binds `agent_id`, policy digest, before/after SHA3-512, and the TISC VM execution receipt (via `commit_receipt`).
- The exported bundle verifies offline, and one flipped byte is rejected.
- The VM receipt and commit receipt were identical across two independent server sessions on the same host.

Not allowed:
- That the TISC gate checks the patch. `bytecode_hex` is supplied by the client, is not pinned by the policy, and is not tied to the staged file's bytes. A trivial program (`LoadImm; Halt`) passes static verification. The gate shows that a verifier-accepted program ran twice under policy with identical receipts, and that the receipt is bound into the commit. Pinning `prog_sha3_512` in policy is a follow-up and is not implemented.
- That this is a general code-generation or path-based filter. The policy is a SHA3-512 allowlist of exact artifact bytes (release manifest, config or firmware promotion, a pre-approved candidate). There is no `src/` allow or `infra/` deny clause.
- That Sigstore, in-toto, or SLSA are "post-hoc only." Admission controllers and in-toto layouts do gate before deploy. The narrower statement is that they verify attestations about artifacts produced elsewhere, whereas here a verifier program runs inside the writer's commit boundary and its receipt is sealed into the same signed record. Whether that difference matters for a given threat model is not established here.
- That this beats Wasmtime+OPA. `docs/research/H07_WASMTIME_OPA_COMPARISON.md` found equal fault-class outcomes, a 3.1x T81 cold-start loss, and a caveat that a custom embedded host could match T81's commit loop. The honest statement is "integrated in one ~5.5 MB binary without external glue." Whether a TISC gate beats Rego on any property is unestablished. A falsifier would be an OPA/Wasmtime pipeline emitting an equivalent signed receipt, which H07 suggests is possible.
- That the 1-byte tamper is a differentiator. A Wasmtime+OPA control with OpenSSL also denies it (H07 W3). It is the integrity close of the demo.
- That the demo shows cross-architecture execution equivalence. Act 3 on another host shows that the signed bundle verifies there. The bytecode is not re-run. Do not call a Docker `linux/amd64` run on Apple Silicon native x86_64; it is emulated.
- Anything about model weights or model identity. Receipts carry `agent_id` (a client-supplied string), not a model hash.

## Observed behavior and discrepancies worth knowing

- A statically valid `WeightsLoad -> ChkShape -> AxVerify -> TMatMul -> Halt` program with no loadable weight trapped at runtime with `ERR_VM_TRAP` (`DecodeFault`), not a policy `SecurityFault`. The demo therefore does not include a runtime-trap beat. The allowlist path for `WeightsLoad` tensor names (`kernel/axion/policy_engine.cpp`) is not exercised by this demo.
- Deny responses are unsigned. There is no signed fault receipt.
- `auto_abort_on_deny` defaults to false for non-isolated transactions. Isolated transactions auto-abort regardless.
- `python -m t81.examples.stranger_proof` fails on the released `t81==2.3.0` wheel installed on macOS arm64 / CPython 3.14 (`No module named 't81.examples'`), although `examples/stranger-proof/README.md` documents it as the install-only path. Running the repo's `ffi/python/t81/examples/stranger_proof.py` against the installed wheel works. Raw record: `results/wheel_verify_macos_arm64_2026-11-30.txt`. This was checked for one wheel only and the packaging cause was not investigated.

## Verification record

Executed in this working tree at commit `8c49c6b86` (uncommitted new files), macOS 26.5.2 arm64, CPython 3.14.3, OpenSSL 3.6.2, `t81` rebuilt with `cmake --build build --target t81 -j4`:

| Check | Result | Raw record |
|---|---|---|
| `python3 -m unittest examples/pre-commit-gate-demo/test_demo.py -v` | 13 tests, OK | `results/local_macos_arm64_2026-11-30.txt` |
| `python3 examples/pre-commit-gate-demo/drive_demo.py --out build/gate-demo-out` | exit 0, all acts as in the beat sheet | same file |
| Released `t81==2.3.0` wheel (macOS arm64): `stranger_proof.py --verify-bundle` genuine / flipped | PASS (exit 0) / FAIL (exit 1) | `results/wheel_verify_macos_arm64_2026-11-30.txt` |
| Demo verifier with `t81.verify_dag` from the wheel | `VERIFIED` | same file |

Not executed:
- Any run on a real Linux x86_64 host. Docker is not installed on the machine used for this record, so no emulated amd64 run was done either. `.github/workflows/pre-commit-gate-demo.yml` (manual `workflow_dispatch` only) builds and runs the demo on a macOS ARM64 runner and verifies the uploaded bundle on an Ubuntu x86_64 runner with the released wheel. It has not been run; its YAML parses, and it has no other validation. Until it runs, no x86_64 result is claimed.
- PyPI lists `t81-2.3.0` wheels for `manylinux_2_28_x86_64` (cp39 to cp314); installing one on Linux x86_64 was not tested.
- Windows, Linux ARM64, and the full ctest suite.

## Scope and research boundaries

This walkthrough demonstrates implemented policy-gated commits, a narrowed TISC verification gate, and offline cryptographic verification on conventional binary hardware. It does not establish production readiness, general ternary speed or superiority, a comparative advantage over Sigstore, in-toto, SLSA, or Wasmtime+OPA, or any hardware advantage. Content identity and signature validity establish integrity under the producer's key. They do not establish the truth or authenticity of provenance. No source, schema, policy grammar, `TISC v1.9.0`, `PUBLIC_API_LOCK.json`, or `include/t81/**` file was modified. Active research holds (`SCG-08 Gate 2 NO-GO`, `F01 M1-M6 STOP`, `H01` / Inv 10A `BLOCKED`, `AXION-AI-001`, `T81-AIOPT-001 M2`, Horizon D `DEC-004`) are unchanged.

Follow-ups intentionally not built: multi-file transaction groups, path-based `.apl` clauses, signed deny receipts, a test-result gate, pinning `prog_sha3_512` in policy, model attestation, and re-running the bytecode on the verifier host.
