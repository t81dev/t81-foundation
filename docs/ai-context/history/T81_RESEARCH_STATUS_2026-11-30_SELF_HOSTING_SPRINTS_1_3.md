# T81 Engineering & Research Status Overlay — `origin/main` `#921` & `cursor/self-hosting-ternary-ai` Sprints 1–3 (`2026-11-30`)

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 Engineering & Research Status Overlay — `origin/main` `#921` & `cursor/self-hosting-ternary-ai` Sprints 1–3 (`2026-11-30`)](#t81-engineering-&-research-status-overlay-—-`originmain`-`#921`-&-`cursorself-hosting-ternary-ai`-sprints-1–3-`2026-11-30`)
  - [1. Advances Merged on `origin/main` Since `8c49c6b8`](#1-advances-merged-on-`originmain`-since-`8c49c6b8`)
  - [2. `cursor/self-hosting-ternary-ai` Branch Summary (Pre-#925; Now Merged to `main`)](#2-`cursorself-hosting-ternary-ai`-branch-summary-pre-#925-now-merged-to-`main`)
    - [2.1 P1–P3 `tx_commit` Hardening & Packaging (`3d4d095b8`)](#21-p1–p3-`tx_commit`-hardening-&-packaging-`3d4d095b8`)
    - [2.2 Sprint 1 — End-to-End Native Ternary Inference (`Tier6` + `SBDR1T2D`)](#22-sprint-1-—-end-to-end-native-ternary-inference-`tier6`-+-`sbdr1t2d`)
    - [2.3 Sprint 2 — AI TISC Codegen, Quality Gate & Governed `tx_commit`](#23-sprint-2-—-ai-tisc-codegen-quality-gate-&-governed-`tx_commit`)
    - [2.4 Sprint 3 — Bounded Self-Hosting Compiler Loop & Offline Ed25519 Verification](#24-sprint-3-—-bounded-self-hosting-compiler-loop-&-offline-ed25519-verification)
  - [3. Preserved Scientific Boundaries, Freeze Rules & Research Holds](#3-preserved-scientific-boundaries-freeze-rules-&-research-holds)

<!-- T81-TOC:END -->


> **Correction (post-`#925`):** `cursor/self-hosting-ternary-ai` was merged to `main` via [#925](https://github.com/t81dev/t81-foundation/pull/925) as merge commit `fc1c8800b`, and the branch has been deleted locally and on `origin`. Every "unmerged" statement below describes the pre-merge pin `4aa043730` and is preserved as historical record. Current `main` is `fc1c8800b`; this snapshot's observations were not re-run against it.

**Status:** Non-normative dated operational snapshot (supersedes the `a4df968a` overlay for `origin/main` status and adds branch-scoped documentation for `cursor/self-hosting-ternary-ai`; preserves all historical overlays, frozen contracts, negative results, and active research holds).  
**Pinned `origin/main`:** `356a3678cfff42b75dc580986f4a168f9ed6249c` (`#921`)  
**Pinned Local Branch (`cursor/self-hosting-ternary-ai`, pre-merge pin; merged via #925):** `4aa0437300d411fe1e85c213f3ed21f32e9f8ede` + local Sprint 1–3 working tree increments  
**Frozen Contracts:** `TISC v1.9.0` (`209` opcodes, `54` KernelCall ordinals) · `docs/governance/PUBLIC_API_LOCK.json` `v2.3.1` (`git diff include/` empty)

---

## 1. Advances Merged on `origin/main` Since `8c49c6b8`

Between `8c49c6b8` (`#912`) and `356a3678c` (`#921`), five pull requests merged onto `origin/main`:

| PR | Merge SHA | Scope | Key Boundary |
| :--- | :--- | :--- | :--- |
| **#914** | `bea04fd61` | Bind imported model identity (`provenance.source_sha3_512`) into `classify-fixed` and `RFC-00D4` receipt handoff; report lexical nested symlink paths in CLI/CanonFS import denials | Repeat `.safetensors` imports preserve `source_sha3_512`; `t81 model import` still does not write CanonFS objects; symlinks remain denied |
| **#913** | `a4df968ad` | Hold reevaluation audit (`docs/records/audits/2026-11-29-hold-reevaluation/`) & `v2.3.1` SDK wheel metadata (`pyproject.toml`, `PUBLIC_API_LOCK.json`, `include/t81/config.hpp`) | All 5 holds stay intact; `v2.3.1` tag remains unpushed, so PyPI still serves `t81==2.3.0` |
| **#920** | `433a8d81b` | Transient HTTP `503`-only `lychee` link check retries (`scripts/ci/lychee_link_check.py`) and resilient Ubuntu `apt` mirror retries (`scripts/ci/apt_retry.sh`) | Permanent link failures still fail fast on first pass |
| **#917** | `e41e98c0d` | Align freeze pins (`v2.3.1`), `spec/rfcs/index.md` / `docs/rfcs/README.md` (`RFC-00D4` companion + draft `RFC-00D8` separation), and `docs/architecture/adr/README.md` (`ADR-0001`–`ADR-0007`) | Non-normative governance/index alignment |
| **#921** | `356a3678c` | Provision model fixtures in `.github/workflows/repro-ledger.yml` before running the weekly repro-ledger CTest sweep | Fixes `t81_cli_contract_test_runner` missing-fixture failures in repro ledger runs |

---

## 2. `cursor/self-hosting-ternary-ai` Branch Summary (Pre-#925; Now Merged to `main`)

### 2.1 P1–P3 `tx_commit` Hardening & Packaging (`3d4d095b8`)
- **`require-prog-sha3-512:` Policy Pinning:** `tools/cli/core/mcp_server.cpp` enforces program hash pinning against `axion_root.apl` inside `t81.tx_commit`, rejecting unpinned or mismatched programs with `ERR_POLICY_HASH_DENIED` (`trit: -1`).
- **`sbdr_path` `SBDR1T2D` Mount in `t81.tx_commit`:** Validates `SBDR1T2D` (`K* = 0`) header invariants and mounts `canonfs_root` into the ephemeral `t81.tx_commit` VM for repeat-determinism double execution.
- **Wheel Packaging & Live Client Test:** `pyproject.toml` adds missing `t81.examples` package inclusion; `tests/ci/test_mcp_tx_commit_prog_pin_and_sbdr_mount.py` verifies live `t81 mcp serve` pinning and `SBDR1T2D` mounting.

### 2.2 Sprint 1 — End-to-End Native Ternary Inference (`Tier6` + `SBDR1T2D`)
- **VM & Tier Ceiling (`vm/vm.cpp`, `vm/vm_support.cpp`, `vm/tensor_helpers.cpp`, `vm/internal/vm_ai_opcodes.inc`):** Enables `Tier5 -> Tier6` promotion (`72,171` shape ceiling) and adds non-canonical host-float transformer fast paths (`RMSNorm`, `RoPE`, causal attention, `SiLU`, embedding) while strictly preserving `canonical_fixed_authoritative()` as the DCP scalar reference path.
- **JIT Comparison Safety Guard (`vm/jit/jit_compiler.cpp`):** Adds `Int` register-tag deopt guards to comparison opcodes (`Cmp`, `Eq`, `Ne`, `Lt`, `Le`, `Gt`, `Ge`) so tagged float/fraction operands deopt cleanly to the interpreter.
- **CLI & Determinism JSON (`tools/cli/core/driver.cpp`, `tools/cli/core/cmd_vm_tisc_ir.cpp`):** `t81 vm run` supports `--canonfs-root`, `--verify-determinism`, and `--json` (`t81.vm-run.v1`); `driver.cpp` conditionally auto-attaches CanonFS only when `T81_CANONFS_ROOT` is set or the loaded program invokes CanonFS/weights/Axion opcodes (`TLoadHash`, `WLOAD`, `WeightsLoad`, `AxRead`, `AxSet`), keeping non-CanonFS `.t81` collection scripts insulated from unmarked `.t81_canonfs` directories.
- **Model Packing & Python Fallback (`tools/pack_ternary_model.py`, `ffi/python/t81/__init__.py`):** Packs synthetic BitNet-shape ternary weights into `SBDR1T2D` + `CanonFS`; Python SDK gracefully sets `_HAS_NATIVE_EXT` and falls back to `<repo>/build/t81` when `_t81` is not compiled in-tree.
- **Local Verification (`tests/e2e/test_native_ternary_inference.py`):** `predicted_tokens: [56, 49]`, `zero_trit_pct: 79.98%`, `vm_dualrail_sparse128_blocks_skipped: 7872`, `repeat_sha3_identical: true`, `execution_sha3_512: 5ee56ee6d08bc6fa8ba24f93ac0589c0318bc1c9bef15c6224e5618e27b31597baa913306ec9fa626492fa27a4ab10a576e55bf7eabdf10d67b078901bbe7fde`.

### 2.3 Sprint 2 — AI TISC Codegen, Quality Gate & Governed `tx_commit`
- **TISC Codegen & Verify-and-Repair Loop (`ffi/python/t81/tisc_codegen.py`):** `TiscProgramBuilder`, `TiscGraphSpec`, `McpToolSession`, and `TiscGraphCompiler` drive a local verify-and-repair loop over `t81.verify_subgraph`.
- **Auto-Quantize Quality Gate (`tools/auto_quantize_gate.py`):** Compares FP32 reference vs quantized ternary logits/perplexity/token agreement before allowing `t81.tx_commit`.
- **Local Verification (`tests/e2e/test_sprint2_ai_codegen_and_quantize_gate.py`):** `10/10` intentional fault repairs, `perplexity_ratio: 0.844746`, `token_agreement: 1.0`, `zero_trit_pct: 80.01%`, `sparse128_blocks_skipped_tx: 8064`, verified fail-closed denials (`ERR_QUALITY_GATE_FAILED`, `ERR_POLICY_HASH_DENIED`), and `trit: 1` pinned `tx_commit`.

### 2.4 Sprint 3 — Bounded Self-Hosting Compiler Loop & Offline Ed25519 Verification
- **MCP `.tisc` Archive Validation & Execution (`tools/cli/core/mcp_server.cpp`):** Supports `.tisc` `Program` archives inside `t81.verify_subgraph` and `t81.run_subgraph`.
- **Self-Hosting Loop (`examples/self-hosting-loop/bootstrap_loop.py`):** Executes the pinned synthetic ternary model inside `T81VM` (`token: 21`) -> applies model-selected peephole + guard-fusion optimization pass (`261 -> 201` instructions; `-60`: `30` `OP_NOP`, `15` `OP_CHK_SHAPE`, `15` `OP_AX_VERIFY`) -> verifies fail-closed denials (`ERR_IMMUTABLE_POLICY_ROOT`, unpinned `ERR_POLICY_HASH_DENIED`) -> commits optimized graph via `t81.tx_commit` (`trit: 1`, `sparse128_blocks_skipped: 8064`) -> exports offline bundle via `t81 receipt export` and verifies `Ed25519` signatures plus 1-byte tamper rejection (`tests/e2e/test_sprint3_self_hosting_bootstrap.py`).

---

## 3. Preserved Scientific Boundaries, Freeze Rules & Research Holds

- **Frozen Public & ISA Surfaces Untouched:** `git diff include/` is empty; `check_tisc_freeze_integrity.py` (`209` opcodes) and `check_kernelcall_abi_freeze.py` (`54` ordinals) pass; `PUBLIC_API_LOCK.json` remains `v2.3.1`.
- **DCP Boundary Preserved:** Non-canonical host-float transformer fast paths and `Experimental` JIT trace paths do **not** supersede `canonical_fixed_authoritative()` or expand the `Deterministic Core Profile` without formal verification.
- **No Ternary Superiority or Production Claims:** Sprints 1–3 run on synthetic BitNet-shape test models and a bounded synthetic TISC optimization graph (`-60` redundant instructions). They demonstrate deterministic tooling, fail-closed policy enforcement, and signed offline auditability — **not** physical ternary silicon advantage, production readiness, or unconstrained autonomous self-modification.
- **All Five Active Research Holds Intact:** `F01-HOST-BOLQ-v1` (`M1–M6 STOP`), `SCG-08 Gate 2` (`NO-GO`), `H01` / Investigation 10A (`BLOCKED`), `AXION-AI-001` (`HD01–HD06`), and `T81-AIOPT-001 M2` (`EXECUTION_BLOCKED`).
