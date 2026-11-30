# Supply-Chain Quarantine Demo: Weight/Adapter Quarantine, TISC Gate & Offline Audit Card

Self-contained walkthrough demonstrating `SBDR1T2D` weight/adapter quarantine, static TISC subgraph gating, deterministic `T81VM` commit execution, and offline Ed25519 receipt inspection using only existing T81 primitives (zero changes to `mcp_server.cpp`, `main.cpp`, `.apl` grammar, `TISC`, `PUBLIC_API_LOCK.json`, or `include/t81/**`).

## Setup & Exact Commands

```bash
# 1. Targeted local build of the native `t81` CLI
cmake --build build --target t81 -j4

# 2. Run the 3-act quarantine & release-promoter demo
python3 examples/supply-chain-quarantine/quarantine_gate.py --out build/quarantine-out

# 3. Inspect the exported forensic bundle offline (terminal + single-file HTML audit card)
python3 examples/supply-chain-quarantine/inspect_bundle.py \
  build/quarantine-out/forensic_bundle \
  --html build/quarantine-out/audit_card.html

# 4. Run the unit test suite
python3 -m unittest examples/supply-chain-quarantine/test_quarantine.py -v
```

## What Each Act Executes

| Act | What runs (`t81 mcp serve --root`, `isolated=true`, `auto_abort_on_deny=true`) | Observed outcome |
|---|---|---|
| **Act 1: Rogue Weight Quarantine** | Stages the allowlisted release manifest paired with a non-allowlisted/tampered `SBDR1T2D` weight blob (`sbdr_path`). | `ERR_SBDR1T2D_POLICY_DENIED`, `trit=-1`, `auto_aborted=true`, live manifest SHA3-512 unchanged, zero orphan files. |
| **Act 2: Unverified Graph Block** | Stages the allowlisted manifest + allowlisted `SBDR1T2D` blob paired with `WeightsLoad -> ChkShape -> TMatMul -> Halt` (omitting `AxVerify`). | `ERR_VM_VERIFY_FAILED` (`REJECT_UNVERIFIED_POLICY`), `trit=-1`, `auto_aborted=true`, live manifest unchanged. |
| **Act 3: Verified Promotion & Seal** | Stages the allowlisted manifest + allowlisted `SBDR1T2D` blob (imported into `CanonFS`) + deterministic TISC v1.9.0 compute subgraph (`LoadImm`/`Add`/`Sub`/`Halt`). Exports `forensic_bundle/` via `t81 receipt export`. | `trit=+1`, `repeat_sha3_identical=true`, `dualrail_fallback_count=0`, `dualrail_sparse128_blocks_skipped=3`, live manifest updated atomically, Ed25519 receipt sealed. |

### Implementation Note on `WeightsLoad` Inside `tx_commit`

`t81.verify_subgraph` statically verifies `WeightsLoad -> ChkShape -> AxVerify -> TMatMul -> Halt`, but `t81.tx_commit` executes `bytecode_hex` inside a fresh ephemeral interpreter VM without an attached runtime tensor table — causing `WeightsLoad` to trap with `DecodeFault` at runtime. Therefore:
- Weight-digest quarantine in `tx_commit` is enforced directly via `sbdr_path` + `policy_admits_hash` (Act 1 -> `ERR_SBDR1T2D_POLICY_DENIED`).
- Static policy-ordering enforcement is demonstrated in Act 2 (`REJECT_UNVERIFIED_POLICY`).
- Act 3 pairs the verified `SBDR1T2D` weight blob + `CanonFS` integrity check with the deterministic pure-compute TISC subgraph from `examples/research/agent-receipt-sidecar/ai_usability_eval.py`, folding both `sbdr_sha3_512` and `vm_execution_receipt` into the signed `commit_receipt`.

## Claims Allowed vs. Not Allowed

**Allowed (directly backed by `test_quarantine.py` and `results/`):**
- A non-allowlisted `SBDR1T2D` weight blob is rejected in-binary before live manifest publication (`ERR_SBDR1T2D_POLICY_DENIED`), with isolated staging auto-aborted and zero orphan files.
- A TISC subgraph missing `AxVerify` before `TMatMul` is rejected statically (`ERR_VM_VERIFY_FAILED` / `REJECT_UNVERIFIED_POLICY`) before live manifest publication.
- On an admitted commit, `t81.tx_commit` seals an Ed25519 receipt binding `agent_id`, `policy_sha3_512`, `before_sha3_512`, `after_sha3_512`, and `commit_receipt = sha3-512(before|after|agent_id|sbdr_sha3_512|vm_execution_receipt)`.
- `inspect_bundle.py` verifies `manifest.sha3-512`, `bundle.json` -> `receipt_raw.json`, the Ed25519 signature (via `stranger_proof` / `t81.verify_dag` when installed, else OpenSSL 3), and transitive `gate_evidence.json` binding completely offline, rejecting a 1-byte flip in `receipt_raw.json` or a forged sidecar digest.

**Not Allowed:**
- **No model-weight provenance beyond the allowlisted `SHA3-512` digest:** content identity proves byte-exact match against `axion_root.apl`, not training provenance, licensing, or safety of weights.
- **No path-based `.apl` rules:** `axion_root.apl` allowlists exact `SHA3-512` digests (`allowed-tensor-hashes`), not filesystem paths or globs.
- **No comparative claims over Sigstore, in-toto, SLSA, or Wasmtime+OPA:** this is a mechanism demonstration, not a head-to-head benchmark (see `docs/research/H07_WASMTIME_OPA_COMPARISON.md` for bounded comparative evidence).
- **No claim that sidecar fields are directly signed:** `prog_sha`, `repeat_sha3_identical`, and `dualrail_fallback_count` in `gate_evidence.json` are unsigned metadata; only `sbdr_sha3_512` and `vm_execution_receipt` are transitively bound via the signed `commit_receipt`.

## Scope & Research Boundaries

This example demonstrates implemented deterministic policy-gating, `SBDR1T2D` digest admission, and offline Ed25519 receipt inspection on conventional binary hardware. It does not establish production readiness, general ternary speed superiority, or physical ternary hardware advantages. All active research holds (`F01 M1–M6 STOP`, `SCG-08 Gate 2 NO-GO`, `H01` / Inv 10A `BLOCKED`, `AXION-AI-001`, `T81-AIOPT-001 M2`, Horizon D `DEC-004`) remain unchanged.
