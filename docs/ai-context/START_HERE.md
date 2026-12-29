> **`v4.0.0` maintenance and PR `#993` refresh (2026-12-29):** `origin/main` is `cc82b445a` (`#988`) with red scheduled CI from citation outages and missed macOS runners. Open PR [`#993`](https://github.com/t81dev/t81-foundation/pull/993) at `c191072f9` carries the CI repairs, the substrate kit, the ARCH-003 watch, and a repository-wide refresh: dependency firewall violations fixed, MCP/receipts/provider governance/Python SDK/CLI classified Governed non-DCP, H07 resynced, a canonical BigInt renderer outside the frozen headers, and a reworked AI Experiments CI. Hosted CI was still running at this snapshot. Full review: [T81_STATUS_2026-12-29_V400_MAINTENANCE.md](history/T81_STATUS_2026-12-29_V400_MAINTENANCE.md). [CURRENT_STATE.json](CURRENT_STATE.json) `selected_view` is `2026-12-29-pr993-repo-refresh`. Locks stay `4.0.0`; holds unchanged. This overlay grants no merge, release, hold lift, or experiment authority.

> **Substrate CI boringness + kit/watch continuity (2026-12-29):** Branch `fix/substrate-ci-kit-continuity` is based on `origin/main` `cc82b445a` (`#988`). It carries the FTXUI archive retry from open PR `#991`, warning-only handling for exhausted transient errors on the listed Investigation 10A citations, a WAF-aware IBM publication check adapted from draft `#992`, a one-time rerun when GitHub assigns no hosted runner, the experimental ternary substrate conformance kit, and the ARCH-003 external evidence watch. Python kit: 4388/4388. C++ kit re-run on macOS arm64: scalar 660, `T81BigInt` 2646, `T81Int<N>` 840, packed 242, all passing; `T81BigInt::str()` still renders 691 of 1816 results as sign-magnitude, all of them negative. Frozen `include/t81/**` unchanged. Holds unchanged. [CURRENT_STATE.json](CURRENT_STATE.json) `selected_view` is `2026-12-29-substrate-ci-kit-continuity`. This overlay grants no merge, release, hold lift, or experiment authority.

> **AI-context hygiene + H05 draft on `fix/spin-substrate-next` (2026-12-13):** Continuity package refreshed without rewriting historical overlays. Follow-up adds draft [`H05_ABSTENTION_COST_PROTOCOL_v0.1.md`](../research/proposals/H05_ABSTENTION_COST_PROTOCOL_v0.1.md) (**execution unauthorized**). Dockerfile `COPY cli/docker/` is already fixed on `main` via `#981` (historical GHCR failure at tag `v4.0.0` remains documentary). Locks stay `4.0.0`. Hold ledger (live): `F01` M1–M6 retired `STOP`; `SCG-08` Option A closed / Option B unauthorized; `H01`/10A `BLOCKED`; `AXION-AI-001` archived/inactive; `T81-AIOPT-001` M2 retired/`EXECUTION_BLOCKED`; `DEC-004` Horizon D planned-only; `TISC v1.9.0` frozen. Clear factual fixes: TISC opcode count **209** (not 81), `RFC-00D8`/`RFC-00D9` Accepted, RFC-00D1 v1 Accepted with out-of-scope remainder, H07 identity aligned to `#906` regime-bounded closure. Oct/Nov “H04/CMP3 reconciliation” next-actions are demoted as dated history. [CURRENT_STATE.json](CURRENT_STATE.json) `selected_view` is `2026-12-13-ai-context-hygiene`. This overlay grants no merge, release, hold lift, or experiment authority.

> **`v4.0.0` Substrate / Ecosystem Separation on `main` (2026-12-11):** `#979` (`8cc9cc53`) added native `t81 receipt verify-packet` and [`docs/architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md`](../architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md). `#980` merged at 10:07 AM ET as `d9d27885` and set `pyproject.toml`, `PUBLIC_API_LOCK.json`, and `SUBSTRATE_CONTRACTS.json` to `4.0.0` (`include/t81/**/*.hpp` layout unchanged; `config.hpp` version constants only). Release notes are [`docs/releases/v4.0.0.md`](../releases/v4.0.0.md). [CURRENT_STATE.json](CURRENT_STATE.json) `selected_view` is `2026-12-11-v400-tagged`. Tag `v4.0.0` is `d9d27885`. PyPI serves `t81==4.0.0`. The GitHub release is [v4.0.0](https://github.com/t81dev/t81-foundation/releases/tag/v4.0.0). The GHCR push failed on the missing `tools/docker` path; the scripts live in `cli/docker/`. Bedrock stays in this repository; IDE plugins, CI actions, orchestrators, dashboards, external evaluation campaigns, and hardware or OS targets stay in separate repositories on `t81>=4.0.0,<5.0.0`. Frozen `TISC v1.9.0` and active holds (`F01 M1–M6 STOP`, `H01`/10A `BLOCKED`, `SCG-08` Option B unauthorized, `T81-AIOPT-001` M2 `EXECUTION_BLOCKED`, `DEC-004` Horizon D planned-only) remain intact.

> **`v3.0.0` Release & Atomic Repo Reorganization Overlay (2026-12-07):** `v3.0.0` is tagged at `db5683ca` (`#949` `v2.4.0` consolidation + Windows 13-test parity + `McpClient` + TSAN/fuzz CI, `#950` `v2.4.1` 17-tool native C++ MCP control plane + `t81.policy_preflight` + `t81 hook eval` + `t81 receipt diff` + `DEC-004` Plane 2 `AdvisoryProposer` + `README.md` refresh, `#951` atomic `30 → 12` primary directory reorganization preserving `include/t81/**/*.hpp`, `#952` QEMU KernelCall ABI freeze path fix, `#954` LCARS Main Access Console `index.html`, and `#955` `3.0.0` version bump + `PUBLIC_API_LOCK.json` `3.0.0`). See [`docs/releases/v3.0.0.md`](../releases/v3.0.0.md). Frozen ISA (`TISC v1.9.0`) and all retired/parked research holds (`F01 M1–M6 STOP`, `H01`/10A `BLOCKED`, `SCG-08` Option B unauthorized, `T81-AIOPT-001` M2 `EXECUTION_BLOCKED`, `DEC-004` Horizon D planned-only) remain intact.

> **Post-`v2.3.1` Consolidation, Second-Frontier & PQC Agility Overlay (2026-12-06):** `v2.3.1` is tagged and published on PyPI (`t81==2.3.1`, native `ubuntu-24.04-arm` wheels cutting ARM64 wheel time `2h 07m → 14m`). Merged onto `main`: `#940` (workflow fixes, native ARM64 wheels, post-`v2.3.1` doc sync), `#941` (`cmd_receipt.{hpp,cpp}` extraction cutting `main.cpp` by `1,726` lines), `#942` (real `libFuzzer + ASan/UBSan` running `fuzz_parser` + `fuzz_vm`), `#943` (workspace `CCACHE_DIR` `2G` + narrowed `hashFiles` eliminating macOS 120s timeout), `#944` (removing disallowed `create-pull-request` in `bench.yml` / `t81lang-repro-hash-refresh.yml`), `#945` (hardening `quality-gate` + `ai-kms-rotation.yml`), `#947` (`fuzz_mcp_jsonrpc` harness + `t81_mcp_jsonrpc_fuzz_smoke_test`), and `#948` (`RFC-00D1` v1 JSON interchange contract **Accepted** + retired-vs-parked hold classification). Issue `#723` (`H04-R03` correctness repair) is closed with documented R1/R2/R3 disposition, and inactive `AXION-AI-001` drafts `#789`–`#791` are closed/archived. Active `v2.4.0` consolidation additions: `16`-tool native C++ MCP server (`t81.receipt_inspect`, `compact: true` schema parity, `receipt_canonfs_ref` on signed receipts, turn-1 policy/quarantine bootstrap, and `t81 mcp init`), pure-Python `t81.McpClient` + clean top-level SDK exports (`t81_mcp_client_test`), Windows `13`-test cross-platform parity (`t81::cli::run_process_capture`, `13/13` passing), `fuzz_mcp_jsonrpc` + `tsan` job wired into `ci.yml`, [`docs/architecture/OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md`](../architecture/OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md), [`docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md`](../user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md), [`examples/agent-airlock-ci/`](../../examples/agent-airlock-ci/), `t81.eval_compare` + real `25`-workflow triage workload, `t81.crypto_agility` + draft [`RFC-00D4-PQC-crypto-agility-addendum.md`](../research/proposals/RFC-00D4-PQC-crypto-agility-addendum.md) (non-blocking for `v2.4.0`, favoring OpenSSL 3.5+ / `liboqs` `ML-DSA-65` for `v2.5.0`), and `scripts/ci/check_status_anchor_sync.py`. Frozen contracts (`TISC v1.9.0`, `docs/governance/PUBLIC_API_LOCK.json` `v2.3.1`) and retired/parked holds (`F01`, `T81-AIOPT-001` M2, `H01`/10A, `SCG-08` Option B) remain intact.

> **Unified `v2.3.1` Release-Train & `SCG-08` Campaign Option A Closure Overlay (2026-12-02):** Read [T81_RESEARCH_STATUS_2026-11-30_SELF_HOSTING_SPRINTS_1_3.md](history/T81_RESEARCH_STATUS_2026-11-30_SELF_HOSTING_SPRINTS_1_3.md) and [`docs/releases/v2.3.1.md`](../releases/v2.3.1.md) first. `origin/main` reached `57fbb04c5` after `#925` (`fc1c8800b`), `#931` (`c08b321f8`), `#935` (`f6a90d760`), `#934` (`b6994753a`), and `#933` (`57fbb04c5`), and the `v2.3.1` release train integrates `#927` (`62f9919f7`, `.apl` path-scoped capabilities, domain-separated `trit = 0` `quarantine_blobs/`, multi-file atomic `target_paths`, top-level JSON-RPC `-32700` recovery, and `t81 receipt inspect` + `t81.inspector`), `#937` (`bb70ccb10`, closed-loop `t81 receipt approve`/`reject` with multi-file CAS `before_sha3_512` drift check, `--require-distinct-approver` Ed25519 custody, and TLA+ `TernaryOSQuarantineResolution.tla`), `#926` (`72a185957`), `#936` (`a3c4c813b`, quarterly AI KMS keyring rotation `active=2026q2`/`next=2026q3`), `#923` (`0907daeea`, pre-commit & supply-chain quarantine demos), `#915` (`3acfd549e`, packed ternary device probes), `#938` (`fe65bd2e6` on pre-execution authorization `24c8022a3`, ratifying [`RFC-00E1`](../../spec/rfcs/RFC-00E1-balanced-ternary-multi-precision-arithmetic-contract.md) and closing `SCG-08` Campaign Option A: **Tier 1 `H02-A` 3-state Markov carry reduction `SUPPORTED`** across $10^7$ contiguous steps, **Tier 2 `H02` software multi-precision limb work `FALSIFIED`** at `12.92×–17.83×` add and `176.83×–203.66×` mul `W_ops` ratio across `64–1024` bits; Option B remains unauthorized), and `#922` (`390a6556b`, `v2.3.1` release records). [CURRENT_STATE.json](CURRENT_STATE.json) `selected_view` is `2026-12-02-v231-release-train`. `docs/governance/PUBLIC_API_LOCK.json` and `pyproject.toml` remain at `2.3.1` (`git diff include/` empty). Frozen `TISC v1.9.0`, `DEC-004` (Plane 2 neural OS helpers remain *Planned / Design Target*), and active holds (`F01 M1–M6 STOP`, `SCG-08 Option B unauthorized`, `H01`/10A `BLOCKED`, `AXION-AI-001 HD01–HD06`, `T81-AIOPT-001 M2 EXECUTION_BLOCKED`) remain intact. Read [ACTIVE_RESEARCH_HANDOFF.md](ACTIVE_RESEARCH_HANDOFF.md) first.

> **Governance-docs hygiene overlay (2026-11-30, earlier snapshot at `a4df968a`):** Observed at `a4df968a` on 2026-11-30, after `#913` (`a4df968adc93426f193cb9d78647399097ad320c`; `#914` was `bea04fd6` and `#912` was `8c49c6b8`). `docs/governance/PUBLIC_API_LOCK.json` `version` and `pyproject.toml` were `2.3.1`. The `v2.3.1` tag was unpushed, so PyPI still served `t81==2.3.0`. Open pull requests from `gh pr list --state open` at that observation were drafts `#789`–`#791`, `#915`, `#917`, and `#919`. An earlier hygiene note named `main` `8c49c6b8` and lock `v2.3.0`, and the retained view `2026-11-29-post-912-intake-handoff` recorded `8c49c6b8` while `2026-11-29-post-v230-h07-closed` recorded `67a23c166`. Frozen ISA remained `TISC v1.9.0`, and active holds remained unchanged.

> **Post-Wave 5 Consolidation & Backlog-Cleared Refresh (2026-11-27):** `main` was then at `5be621553` with `0` open Dependabot PRs and **only the 15 governance-held PRs then remaining open** (`#859` `SCG-08 Gate 2 NO-GO`, `#804`–`#814` `F01-HOST-BOLQ-v1`, `#789`–`#791` `AXION-AI-001`). Merged since `8aa086906`: Wave 3 (`#887` M3 Python SDK, `AcceleratorBackend`, cross-compiler Ed25519), Wave 4 (`#888` `DpeMcpCoordinator` + TLA+ `DpeBatchCommit`, `t81 enclave run`), Stratified Blueprint (`#896` `AI_OS_STRATIFIED_BLUEPRINT.md`, `DEC-004`, Horizon D — *Planned / Design Target*), KEV/advisory fail-closed MCP gating & `t81 receipt export` (`#897`), Wave 5 BitNet-2B streaming & Apple M2 dispatch receipt (`#898`), `docs/architecture/` reconciliation & 19 link fixes (`#899`), root docs reconciliation (`#900`), consolidated Wycheproof Ed25519 + Three-Plane `ERR_PLANE_BYPASS_DENIED` + TLA+ `PlaneTransitionInvariant` + differential oracles (`#901`), `SCG-08` Gate 1 audit record (`#854`), CI `set -o pipefail` / `check_architecture_coherence.py` + LP64 `-Wformat` fix (`#853`), historical research PR archive under `docs/research/archive/` (`#902`, closing 16 historical PRs), and RFC index / ADR collision hygiene (`#851`). [CURRENT_STATE.json](CURRENT_STATE.json) updated to `2026-11-27-post-wave5-backlog-cleared`. All frozen contracts (`TISC v1.9.0`, `PUBLIC_API_LOCK.json` `v2.2.0`), held PR `#859`, and active research holds remain intact.

> **Stratified Neural-Symbolic AI OS Blueprint & Advisory-Only Boundary (`DEC-004`, 2026-11-26):** Horizon D architecture is documented in [`docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md`](../architecture/AI_OS_STRATIFIED_BLUEPRINT.md) (strictly *Planned / Design Target*; neural OS subsystems are **not** currently implemented). Per `DEC-004` in [`DECISIONS_AND_GOVERNANCE.md`](DECISIONS_AND_GOVERNANCE.md), all learned/neural OS helpers are restricted to **Plane 2** as advisory-only proposers with zero direct write authority to `CanonFS` or `axion_root.apl`, must declare their `reproducibility_class` (`Neural ≠ Stochastic`), and must retain a compiled deterministic fallback in Planes 3/0.

> **Post-Waves 0–4 & Phase 3 Sparse-Aware Dispatch Refresh (2026-11-26):** `main` was then at `8aa086906` with 100% green post-merge CI (`T81 Foundation CI`, `Cross-Platform Determinism Verification`, `CodeQL`, `runtime-contract`, `Format Check`) and `0` open Dependabot PRs. Merged since 2026-11-24: Waves 0–4 (`#873` H06-MEM-04 regime dispatch + Metal GPU, `#874` M1 `CURRENT_STATE.json`, `#875` docs archive/freshness, `#876` Wave 1 orphan/root hygiene, `#877` Wave 2 `docs/ai-context/history/` + `.cursorrules` dedup, `#878`/`#879` Wave 3 `CMakeLists.txt` modularization `2,322 → 326` lines + CTest `WORKING_DIRECTORY` + `x86_64` `ai_usability_eval.py` fix, `#880` Wave 4 Apple M2 `R3` `metal_min_work_ops=32M` & `R4` 8-worker cap), Workstream A (`#881` `Inference Benchmark` PR-based push flow fixing `GH006`), Workstream B (`#882` Phase 3 `R3`/`R4` `32 MiB` boundary + `metal_min_nonzero_density=0.30` sparse-aware dispatch + `8/8` `test_regime_dispatch` suites; Apple M2 `1024×4096 OUT_OF_CORE B=16` dense ternary `43.8–47.1 GOPS/s` on `R3` Metal vs 75%-sparse `INT8_Sparse128` `83.8 GOPS/s` on `R4` 8-core CPU), and Workstream C Dependabot batch (`#866`, `#868`, `#870`, `#883` atomic `codeql-action/*` `4.39.4` + `.github/dependabot.yml` group, closing `#867`/`#869`/`#871`). [CURRENT_STATE.json](CURRENT_STATE.json) updated to `2026-11-26-waves-0-4-phase3-merged`. Next queued lanes (not started on that date): M2 (persistent MCP receipt ledger) and M3 (Python SDK governed execution). All frozen contracts (`TISC v1.9.0`, `PUBLIC_API_LOCK.json` `v2.2.0`), held PR `#859` (`0b6aca82a`), and active research holds (`F01 M1–M6 STOP`, `SCG-08 Gate 2 NO-GO`, `H01`/10A `BLOCKED`, `AXION-AI-001 HD01–HD06`) remain intact.

> **Post-`v2.2.0` M1 Provider Contract Merged & H06-MEM-04 Refresh (2026-11-24):** `main` was then at `dd39decbb` (merged `#861` TernaryOS v0.2 MCP tx isolation + `ai_usability_eval.py`, `#862` TLA+ `TernaryOSTransactions` TLC CI `14,227,489` states / `0` errors, `#863` Xeon `L=64` AVX2 metrics, `#864` off-L3 `>480 MiB` DRAM sweep Run `#45328018712`, `#872` `ai_usability_eval.py` `23/23` adversarial trials + L3-vs-DRAM crossover note, and `#865` M1 provider-neutral execution contract [PROVIDER_EXECUTION_CONTRACT_v0.1.md](../research/proposals/PROVIDER_EXECUTION_CONTRACT_v0.1.md), `ProviderGovernor`, `T81VmProvider` + `ControlledProvider`, CanonFS evidence persistence, `AT-01..AT-10`, and schema conformance; `#873` H06-MEM-04 regime dispatch + Apple Metal GPU path was open & re-running CI at `f1f28d219`; `#859` then remained open/held at `0b6aca82a`; `#860` closed as superseded). [CURRENT_STATE.json](CURRENT_STATE.json) updated to `2026-11-24-m1-provider-merged`. Next queued lanes (not started on that date): M2 (persistent MCP receipt ledger) and M3 (Python SDK governed execution). All frozen contracts (`TISC v1.9.0`, `PUBLIC_API_LOCK.json` `v2.2.0`) and research holds (`F01 M1–M6 STOP`, `SCG-08 Gate 2 NO-GO`, `H01`/10A `BLOCKED`, `AXION-AI-001 HD01–HD06`) remain intact.

> **Latest `v2.2.0` & Coexistence / TernaryOS v0.2 status (2026-11-23):** Read [T81_RESEARCH_STATUS_2026-11-23_V220_POSTMERGE.md](history/T81_RESEARCH_STATUS_2026-11-23_V220_POSTMERGE.md) and [T81_RESEARCH_STATUS_2026-11-23_BY_AI_FOR_AI_COEXISTENCE.md](history/T81_RESEARCH_STATUS_2026-11-23_BY_AI_FOR_AI_COEXISTENCE.md) first. `v2.2.0` was then live on PyPI (`31` files incl. `cp314`) and GitHub Releases (`11` assets); `origin/main` (`b2248e457`) then included `#847` (MCP jail), `#858` (`lychee` retries), `#857` (CanonFS flush/target-failure tests), `#856` (AArch64 QEMU serial round-trip), and `#855`. Reconciled with [TERNARYOS_ARCHITECTURE_v0.2.md](../research/proposals/TERNARYOS_ARCHITECTURE_v0.2.md), [TERNARYOS_BOOT_TO_RECEIPT_CONTRACT_v0.1.md](../research/proposals/TERNARYOS_BOOT_TO_RECEIPT_CONTRACT_v0.1.md), and [TERNARYOS_MULTI_AGENT_CAPABILITY_BUDGET_v0.2.md](../research/proposals/TERNARYOS_MULTI_AGENT_CAPABILITY_BUDGET_v0.2.md): `10` accepted (`+1`) / `16` negative (`-1`) routing ledger constraints, `R1`/`R2` routing (`M==1, s>=90% -> CPU_1T_SBDR128_SIMD`; `s>=75%` for `M>=4` or `75%<=s<90%` at `M==1` `-> GPU_R1_BitmaskSkip_Pop`; `GPU_R1_DualRail_Pop`; `CPU_4T_INT4W`/`CPU_4T_INT8W`; `k_star_prepacked == 0`), explicit `{-1, 0, +1}` semantics (`0` strictly inert/zero-skip/unmeasured incl. `x86_64` AVX2 until `ubuntu-24.04` JSON is recorded), and immutable `axion_root.apl`. All `F01`, `SCG-08` Gate 2, `H01`/10A, and `AXION-AI-001` holds remain intact.

> **Latest post-`v2.1.0` modularization & CI status (2026-11-20):** Read [T81_RESEARCH_STATUS_2026-11-20_MONOLITH_SPLIT.md](history/T81_RESEARCH_STATUS_2026-11-20_MONOLITH_SPLIT.md) first. `main` at `217cc0698` completed the `main.cpp` (`11,135 → 4,107` lines, `-63.1%`) and `vm.cpp` (`7,762 → 3,133` lines, `-59.6%`) monolith splits (`-11,657` lines total, zero locked-header or behavioral changes), adds Python SDK `v2.1.0` Dual-Rail/Axion/SHA3 bindings + RFC-00D1 export negative tests (`7/7`), and fixes Windows MSVC/clang-cl CI + Intel oneAPI GPG key URL. All platform builds (Linux/macOS/Windows) and core gates were green; all `F01`, `SCG-08` Gate 2, `H01`/10A, and `AXION-AI-001` holds remain intact.

> **Latest `v2.1.0` status (2026-11-19):** Read [T81_RESEARCH_STATUS_2026-11-19_V210_CONSOLIDATION.md](history/T81_RESEARCH_STATUS_2026-11-19_V210_CONSOLIDATION.md) first. Tagged `v2.1.0` at `9ddeeccda` (`main` at `f25387cb7`, `PUBLIC_API_LOCK.json` synced to `2.1.0`, 18/18 governance scripts passing under `set -euo pipefail`, `AI Experiments CI` green). Adds 15-tool hardened native C++ MCP server (`ScopedJsonParser`, `t81.diff_check`, `t81.memory_search`, `t81.adapter_apply` dense/`SBDR1`, halting `t81.run_subgraph`), NEON + AVX2 `T81VM` Dual-Rail `TMatMul` with block-zero skip & `SBDR1T2D` direct `CanonDualRailRhsCache` load (`t81_dualrail_sbdr_vm_test` in CTest), `BF16`/`SBDR1T2D` Safetensors ingest verified on `models/tiny-random-llama-exported.safetensors`, grouped `t81 --help` / `t81 help mcp` + CLI manual parity, and preserved negative findings (1-stage ternary KV-cache tie collisions, dense VSA vs fair 1-bit binary, `INT4×Ternary` 4-plane compute crossover). All `F01`, `SCG-08` Gate 2, `H01`/10A, and `AXION-AI-001` holds remain intact.

> **Latest `v2.0.1` + Dual-Rail & Full-Stack VM Integration status (2026-11-19):** Read [T81_RESEARCH_STATUS_2026-11-19_V201_DUALRAIL_FULLSTACK.md](history/T81_RESEARCH_STATUS_2026-11-19_V201_DUALRAIL_FULLSTACK.md) first. `v2.0.1` is tagged at `f3b41b583` (`v2.0.0` remains frozen at `7d4582ce5`), `Python Wheels` passed 6/6 platforms, and `main` (`16d083136`) lands `BM_DualRailTrit` (`14.4×` NEON pack, `K*=5.4`), `+47%` lexer speedup, zero-copy Apple M2 Metal fused decode (`89.1 GB/s`, `3.32 TOPS`, bit-exact `CPU == GPU` `SHA3-512`), `t81.verify_subgraph` (11th MCP tool), Seam 1–3 `CanonFS → Axion → TISC → T81VM → DualRail` integration (`24k×–35k×` VM `TMatMul` speedup), and preserved negative results (MCP AST cache, manual Keccak-f unrolling, ARM64 CSA-3, `T81Prob<27>` vs `int64_t`). All `F01`, `SCG-08` Gate 2, `H01`/10A, and `AXION-AI-001` holds remain intact.

> **Latest `v2.0.0` + Agent Airlock status (2026-11-18):** Read [T81_RESEARCH_STATUS_2026-11-18_V2_MCP_AIRLOCK.md](history/T81_RESEARCH_STATUS_2026-11-18_V2_MCP_AIRLOCK.md) first. `v2.0.0` is tagged and frozen at `7d4582ce5`; `main` (`47fa1c399`) adds native C++ `t81 mcp serve` (`~109 µs` warm `gate_check`), `t81 ai checkpoint-verify`, `RFC-00D4` signed receipts + multi-agent `verify_dag` (`11/11` gauntlet scenarios, `0.0%` unauthorized side effects), `deterministic-risk-triage`, and Linux/wheel CMake fixes. All `F01` (`M1–M6 STOP`), `SCG-08` Gate 2 (`NO-GO`), `H01`/10A (`BLOCKED`), and `AXION-AI-001` (`HD01–HD06` open) holds remain intact.

> **Latest PM operational status (2026-11-17):** Read [T81_PM_STATUS_2026-11-17.md](history/T81_PM_STATUS_2026-11-17.md) first. `#801` is merged (`0c89cec6a`), `#802`/`#823` are closed as superseded, `#790`/`#791` are flagged for `ADR-0008` renumbering, and `#798` + `#829` (Batch 1) are in CI. All `F01` (`M1–M6 STOP`), `SCG-08` Gate 2 (`NO-GO`), `H01`/10A (`BLOCKED`), and `AXION-AI-001` (`HD01–HD06` open) holds remain intact.

> **Selected-PR reconciliation (2026-11-17):** Read [T81_RESEARCH_STATUS_2026-11-17_PR824.md](history/T81_RESEARCH_STATUS_2026-11-17_PR824.md) and the new dated view in [CURRENT_STATE.json](CURRENT_STATE.json). PR #824 is squash-merged at `ab15820a2dd8ebcadde0efecf1fbb0d43b57d3f9`; PR #823 is closed as superseded. **F01-HOST-BOLQ-v1 NOT ADOPTED; residual risks NOT ACCEPTED; M1–M6 STOP; `linux_relock_required=true`.** Earlier dated status overlays are indexed in Section 14 below.

# T81 Research Continuity — START_HERE

**Document ID:** `docs/ai-context/START_HERE.md`
**Version:** 1.0.4 · **Last Reviewed:** 2026-12-29
**Source Snapshot:** branch `fix/substrate-ci-kit-continuity` at `c191072f9bf74bf74e47544d48bfaa56de4c97d3`, based on `origin/main` `cc82b445a79205521954dd8f4c029f7ceedb53dc` (refresh before use; tag `v4.0.0` remains `d9d27885`)
**Status:** Non-normative navigation and research handoff index; not an accepted contract or independent verification

---

## 1. T81 Identity in One Paragraph

T81 Foundation is an implemented experimental computing architecture and scientific research platform investigating alternative digital representations (balanced ternary, Base-81 tryte grouping, adaptive radix tiering) and policy-governed deterministic execution. T81 defines TISC (Ternary Instruction Set Computer) as its core computational instruction contract, with bounded cross-profile execution demonstrated across both a hosted virtual machine (T81VM) and a bare-metal freestanding microkernel environment (Axion OS on AArch64 QEMU). The program combines scientific research into mathematical, algorithmic, and physical substrate advantages (Track R) with foundation systems engineering for bit-exact cross-platform determinism, content-addressed artifact identity via CanonFS, pre-side-effect policy authorization via Axion, and detached accountable evidence verification (Track F). T81 is not a commercial desktop operating system or a production CPU product; it is a functioning experimental computational architecture and hypothesis-driven empirical research instrument designed to determine under what exact assumptions, workloads, cost models, and physical substrates non-binary computational representations yield defensible advantages over optimized conventional baselines.

---

## 2. Research Mission and Boundaries

The central scientific question of T81 is:

> **Under what assumptions, workloads, cost models, and physical substrates can ternary or alternative computational representations demonstrate reproducible, practically meaningful advantages over appropriately optimized conventional alternatives?**

### Core Boundaries
- **Exploratory Science vs. Productization:** The researcher's objective is scientific discovery. Do not confuse working software prototypes with validated physical or computational advantages.
- **Track R (Scientific Computing & Alternative Representations):** Focuses on radix theory, balanced ternary arithmetic, 3-state algebra, adaptive tiering, and low-bit weight formats.
- **Track F (Foundation Systems & Governance Engineering):** Studies scoped deterministic execution (DCP), math surfaces covered by accepted [RFC-0030](../../spec/rfcs/RFC-0030-deterministic-math-subsystem.md), CanonFS identity and the accepted v1 [RFC-00D1](../../spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md) interchange, and Axion pre-side-effect policy paths. Draft [RFC-00D2](../../spec/rfcs/RFC-00D2-daios-target-architecture-and-sequencing.md) is a target-architecture map, not an Axion enforcement contract. Track F supports Track R; it does not prove ternary superiority.
- **Track M (AI-Assisted Research Methodology):** Tracks prompt-to-code provenance, AI error rates, and research iteration trustworthiness.

---

## 3. Document Loading Order

When initializing a new research session, load the six continuity documents in this precise order:

1. [`docs/ai-context/START_HERE.md`](START_HERE.md) — Operational entry point, rules of engagement, and authority rules (this document).
2. [`docs/ai-context/RESEARCH_IDENTITY.md`](RESEARCH_IDENTITY.md) — Fundamental scientific mission, Knuth/CWEB lineage, and canonical H01–H08 hypothesis register.
3. [`docs/ai-context/SYSTEM_ARCHITECTURE.md`](SYSTEM_ARCHITECTURE.md) — Architecture map, component responsibilities, Mermaid diagram, and DAIOS target layers ([RFC-00D2](../../spec/rfcs/RFC-00D2-daios-target-architecture-and-sequencing.md)).
4. [`docs/ai-context/EVIDENCE_AND_FINDINGS.md`](EVIDENCE_AND_FINDINGS.md) — Scientific evidence index, negative findings, commit pins, and reproduction commands.
5. [`docs/ai-context/DECISIONS_AND_GOVERNANCE.md`](DECISIONS_AND_GOVERNANCE.md) — Accepted decisions, rejected alternatives, PR lineage, RFC status, and safety boundaries.
6. [`docs/ai-context/ACTIVE_RESEARCH_HANDOFF.md`](ACTIVE_RESEARCH_HANDOFF.md) — Operational snapshot, active blockers, primary next research action, and session handoff template.

---

## 4. Authority Depends on the Question

1. **Scientific identifiers and historical lineage:** The [H01–H08 register](../research/continuity/HYPOTHESIS_REGISTER_v1.json) and [Master Continuity Charter](../research/continuity/MASTER_CONTINUITY_CHARTER_v1.0.md) govern canonical hypothesis identities, source lineage and historical scope.
2. **Normative implementation requirements:** Accepted specifications and explicitly adopted contracts define required behavior for their declared surfaces. Draft RFCs—including [RFC-00D2](../../spec/rfcs/RFC-00D2-daios-target-architecture-and-sequencing.md) and [RFC-00D0](../../spec/rfcs/RFC-00D0-base81-aware-tcp-ip-stack.md)—remain proposals. Implementation code and passing tests cannot override an accepted contract.
3. **Empirical observations:** Pinned source, independent oracle, raw experimental artifacts, executed assertions, corrective reports and actual CI receipts establish what was observed in the exact tested scope. If observed behavior conflicts with a contract, document the discrepancy and seek correction or authorization; never redefine the contract by inference.
4. **Current operational decisions:** Dated maintainer approvals and freshly checked GitHub branch/PR state determine what is currently authorized or integrated. A PR description, AI report, or green check alone does not grant permission.
5. **This continuity package:** A non-normative index to primary records. Its summaries never supersede canonical sources, recorded negative evidence, or acceptance decisions.

**Conflict rule:** Separate normative requirements, actual implementation behavior and scientific evidence. Cite both conflicting sources and stop short of declaring either an unauthorized amendment or a new scientific conclusion.
---

## 5. Evidence Classification Rules

Every claim or finding in T81 research must be explicitly tagged with its evidence tier:

| Tier | Definition | Standard of Proof Required |
| :--- | :--- | :--- |
| **Tier A** | **Reproduced on Pinned Source:** Executed and verified locally with pinned commit SHA and reproducible artifacts. | Runnable test/experiment script passing cleanly under default toolchain. |
| **Tier B** | **Inspected Source Code:** Verified by direct inspection of implementation code, but without executable integration test. | Code path and line references in active repository files. |
| **Tier C** | **Historical / External Report:** Unverified AI synthesis, user report, or historical document. | Document reference; marked explicitly as UNVERIFIED. |
| **Tier D** | **Mathematical / Model Derivation:** Theoretical derivation or software model under explicit stated assumptions. | Formal proof or Python script model with explicit parameter boundaries. |
| **Tier E** | **Proposal / Speculation:** Unimplemented design proposal, hypothesis, or future hardware aspiration. | Explicitly labeled as PROPOSAL or SPECULATION. |

---

## 6. Current-State Verification Requirements

Before taking any operational or research action:
- **Do NOT assume code works because a README describes it.** Inspect the source files and run the corresponding CTest target or verification script.
- **Do NOT assume a PR is merged or CI is green.** Verify git branch heads using `git log` or `git status`.
- **Do NOT re-explain or re-open resolved decisions.** Check [`docs/ai-context/DECISIONS_AND_GOVERNANCE.md`](DECISIONS_AND_GOVERNANCE.md) before proposing architectural shifts.

---

## 7. Prohibited Assumptions and Overclaims

Research agents are strictly forbidden from repeating or generating the following invalid claims:

1. **PROHIBITED:** Claiming software CPU ternary arithmetic or SWAR tryte packing provides an execution speedup on general-purpose binary CPUs (Falsified in the tested workloads: software tryte addition was $10.6\times$ slower than 64-bit binary ALU addition; historical cache-resident packed 2-bit ternary AVX2 matrix-vector multiplication measured **12.91 GFLOP/s** versus **17.15 GFLOP/s** for native INT8 AVX2, or **75.3%** of the binary baseline throughput, consistent with a SIMD decode tax). These are workload-specific negatives, not universal radix claims.
2. **PROHIBITED:** Claiming T81 is a commercial operating system running on physical ternary microprocessors (Falsified: no physical ternary silicon exists in the repository; all execution uses binary hardware emulation).
3. **PROHIBITED:** Claiming that a custom VM is strictly necessary **or** that Wasmtime + OPA has already demonstrated equivalent safety in the complete Baseline-X protocol. The [bounded precursor report](../../examples/governance/accountable-computation/REPORT.md) did not deploy Wasmtime/OPA; the [claim register](../../research/experiments/research_001/CLAIM_REGISTER.md) leaves that comparison under active test. The later [H07 comparison](../research/H07_WASMTIME_OPA_COMPARISON.md) closed H07 as `PARTIALLY SUPPORTED (REGIME-BOUNDED)`, and Protocol 001 remains `NOT READY`.
4. **PROHIBITED:** Redefining, renumbering, or silently closing canonical hypotheses H01–H08.
5. **PROHIBITED:** Treating bounded cross-profile execution correctness (CPA-004/CPA-005) as proof of ternary speed, energy, or hardware performance superiority.
6. **PROHIBITED:** Asking incoming AI agents to re-establish whether bounded cross-profile TISC execution works. The cross-profile agreement between hosted T81VM and freestanding Axion OS across 25 observation boundaries is established evidence.

---

## 8. Research Continuation Protocol & Contradiction Resolution

### Continuation Protocol
1. Load all six `docs/ai-context/` documents in sequence.
2. Read [`docs/ai-context/ACTIVE_RESEARCH_HANDOFF.md`](ACTIVE_RESEARCH_HANDOFF.md) to identify the primary next research action.
3. Formulate a falsifiable experiment or bounded implementation task.
4. Run only task-authorized, available verification commands; log exact commands and failures, or mark them NOT RUN.
5. Inspect exact source, test output, artifact identities and live PR status with available read-only tools.
6. Propose a dated handoff entry, and append it only within the authorization scope of the current task. Do not rewrite canonical append-only history.

### Resolving Contradictions
If repository files contain conflicting statements:
1. Do NOT silently choose the convenient version.
2. Report the explicit contradiction, citing exact file paths and commit SHAs.
3. Apply Section 4 to distinguish normative contract, empirical observation and current approval; do not promote observed defects into contract changes.
4. Record the contradiction in [`docs/ai-context/ACTIVE_RESEARCH_HANDOFF.md`](ACTIVE_RESEARCH_HANDOFF.md) under "Unresolved Contradictions."

---

## 9. Rules for Updating the Continuity Package

- The six files in `docs/ai-context/` are a living, non-normative research index.
- `ACTIVE_RESEARCH_HANDOFF.md` is updated at the conclusion of every research session using the append-only session handoff template.
- `START_HERE.md`, `RESEARCH_IDENTITY.md`, `SYSTEM_ARCHITECTURE.md`, `EVIDENCE_AND_FINDINGS.md`, and `DECISIONS_AND_GOVERNANCE.md` are modified only when a new empirical finding, accepted RFC, or governance decision supersedes previous state.
- Never erase historical evidence or negative experimental results when updating documents.


---

## 10. Latest Operational Addenda (2026-10-29)

For any new ChatGPT, Codex or Jules session, **read the latest dated sections before relying on earlier PR tables or next-action instructions**:

1. [ACTIVE_RESEARCH_HANDOFF.md — Section 8](ACTIVE_RESEARCH_HANDOFF.md#8-operational-update--2026-10-29-pr-reconciliation-and-governance-validation) records the current CMP3 cleanup, #637 file-identity audit, governance validation blockers and next authorized action.
2. [DECISIONS_AND_GOVERNANCE.md — Section 7](DECISIONS_AND_GOVERNANCE.md#7-dated-governance-and-pr-disposition-addendum--2026-10-29) records checked PR dispositions and explicit maintainer decision boundaries.

These are **non-normative operational overlays**, not amendments to the H01–H08 register, RFC acceptance records, or archived experimental results. The snapshot SHA in this document's header is historical; refresh the current `main` SHA, relevant PR heads and hosted check results before acting. Do not use stale PR status statements from earlier sections as current truth.

---

## 11. Operational reading order — 2026-10-31

**Verified repository reference for this documentation update:** `main@f775680aba7db200691c0f4e2a3174b0e7e51581`. This section is a non-normative overlay, not an alteration of accepted RFCs or historical research.

1. Read [BOOTSTRAP.md](BOOTSTRAP.md#2026-10-31-fast-current-state-overlay) for the short current-state overlay after the foundational six-file orientation.
2. Read [ACTIVE_RESEARCH_HANDOFF.md](ACTIVE_RESEARCH_HANDOFF.md#9-operational-reconciliation--2026-10-31) for newer PR and task status; older 2026-10-29 next actions are dated history, not automatic instructions.
3. Source-check every assertion against the pinned experiment or PR head. **Do not treat path-based archaeology Tier A tags, PR body summaries, or an unmerged implementation as independently reproduced evidence.**
4. **H04-R02:** original methodology received Classification D; the corrected conditional abstract-cost observation `boundary_oscillation`, 10-bit Tier-0 control, `AT=1210 < AB=1250` at `r=1.60`, crossover `5/3`, remains distinct from native-capacity parity or physical hardware superiority. Do not assert a universal negative.
5. **Tier A standard for new claims:** exact source revision, executed command/configuration, environment, input identities, output/exit receipt, and precisely bounded scope; independent replay status must be disclosed. A file path or a test's existence is not execution proof. Historical Tier A entries in this package are source-reported until their receipts are independently checked.

The PR head and authorization status can change after this snapshot; refresh before use.

---

## 2026-10-31 continuity reconciliation

The `Source Snapshot` above is a historical observation, not the live repository head. `BOOTSTRAP.md` and `ACTIVE_RESEARCH_HANDOFF.md` have independently dated observations; their differing commit pins must not be silently combined into one state. Refresh `main`, open PR heads, CI receipts, and authorization records before action. The ADM-2 local candidate report described below is not merged evidence.

---

## 2026-10-31 research synthesis and publication boundary

**Current publication posture:** A provisional comprehensive research assessment has been prepared in the research conversation; it is **not** a canonical, independently audited repository publication. Do not cite an unpublished local PDF/Markdown draft as primary evidence. The source hierarchy in §4 still governs every claim.

**New-instance reading rule:** Read the canonical [hypothesis register](../research/continuity/HYPOTHESIS_REGISTER_v1.json), [continuity charter](../research/continuity/MASTER_CONTINUITY_CHARTER_v1.0.md), and [evidence index](EVIDENCE_AND_FINDINGS.md) before synthesizing T81's achievements. Read [active handoff](ACTIVE_RESEARCH_HANDOFF.md) for dated PR dispositions, then refresh GitHub. **Scientific acceptance, repository integration, and production readiness are distinct states.**

**Executive synthesis:** T81 is an experimental computing and governed-execution research framework, not proof of generalized ternary superiority. It has working, scoped software and correctness evidence, important negative results, and unresolved physical and comparative hypotheses. Its next publication should explain both demonstrated engineering and what remains unproven. PR #660's benchmark/RFC classifications are not an accepted denominator until corrected and independently checked.

---

## 2026-11-01 active AIOPT M2 research boundary

**Read first for current M2:** [active handoff](ACTIVE_RESEARCH_HANDOFF.md), [decision gate #671](https://github.com/t81dev/t81-foundation/pull/671), [candidate protocol #672](https://github.com/t81dev/t81-foundation/pull/672), [Codex audit #673](https://github.com/t81dev/t81-foundation/pull/673), and [Jules review #674](https://github.com/t81dev/t81-foundation/pull/674). These PRs were observed open and unmerged on 2026-11-01; refresh before relying on status.

**Disposition:** `M2_RESEARCH_QUESTION_REFINEMENT_REQUIRED — EXECUTION_BLOCKED`. Distinguish S (adaptive software representation), A (algorithm routing), and T (ternary-specific attribution). T is the long-horizon scientific objective; positive S/A findings do not establish T. Polynomial evaluation in #672 is a proposed, **unaccepted** S/A workload, not an approved benchmark. The seven P1 blockers in #673 remain open. No experimental execution, CI bypass, governance activation or merge is authorized by these notes.

---

## 12. Cross-Profile Architecture (CPA-001 through CPA-005) Summary — 2026-11-05

**Verified repository state:** Snapshot base `803075e9f7e36ed4b5318a8d2ddaacf62ae0a7e4`; current `main` at `ea6d031a8117341fe03013cc9d5473de1b07727d`; PR #709 is an **open draft PR (unmerged)** at head `b803bf916a1b1e44129f3a07abf96fa6103c51fc` on branch `origin/experiment/cpa004-freestanding`.

The Cross-Profile Architecture (CPA) program achieved a major milestone:
1. **Implemented Bounded Cross-Profile Architecture:** T81 now has proven cross-profile execution of TISC bytecode between user-space (hosted T81VM) and bare-metal (freestanding Axion OS microkernel on AArch64 QEMU).
2. **Deterministic Oracle Alignment:** A 351-byte canonical program (SHA-256 `b0649777...`, 17 opcodes) executes across 24 instructions and reaches identical state at all 25 observation boundaries (R0–R80, logical memory, flags, system registers R75–R80).
3. **Execution Correctness $\neq$ Ternary Superiority:** Proving the engine works across profiles resolves the question of whether T81 is a functioning architecture. It does not establish ternary performance, density, or energy superiority over binary baselines.
4. **Preserved Discrepancies:** Four normative discrepancies remain documented without silent resolution:
   - Memory addressing: Direct logical addressing (runtime/semantics) vs register-indirect (`spec/tisc-spec.md`).
   - Branch target & condition: Direct immediate target + R[B] zero-test (runtime/semantics) vs register-indirect + FLAGS-based conditional branches (`spec/tisc-spec.md`).
   - TXor truth table: Balanced wrapped difference (`(lhs - rhs + 1) % 3 - 1`) vs ambiguous "Sum" label.
   - Opcode inventory: 174 capability-frozen vs 209 registry entries vs 244 named C++ header opcodes vs 247 numerical interval with 221–223 undefined.

---

## 13. Current research gate — 2026-11-05, after CPA-006 and ISA-001

**Current main:** `7afa4f1a424be6c65fab28f8e5bcf4fddc3ef762` (observed 2026-11-05). This addendum supersedes earlier *live status and next-action* text, not historical source identities or approvals. PR #711 merged the preceding CPA-001–005 continuity refresh to main; its seven changed files were README.md and the six canonical AI-context files.

**Established, bounded:** CPA-006 reports 19/19 frozen-oracle cases, three hosted and three fresh AArch64 QEMU executions per case (57+57), and 1,190 validated state records. Outcomes include normal Halt, runtime traps, admission rejection, and instruction-budget exhaustion. The experiment does not establish full ISA conformance, physical ternary performance, or independent-person replication. See [CPA-006 acceptance report on its merged integration branch](https://github.com/t81dev/t81-foundation/blob/514fa17cf5629a7aea9ebb1b035f01f3ef7687f3/experiments/cpa006/README.md).

**Actual integration:** PR #710 is merged into `experiment/cpa005-integration-base` (merge result `514fa17cf5629a7aea9ebb1b035f01f3ef7687f3`), **not main**. PR #709 (CPA-004 evaluator) remains open draft and PR #707 (CPA-002 matrix correction) remains open. Main describes the CPA findings but does not carry these experimental evaluator paths. Do not equate identical file content, a merged PR, and main-branch ancestry.

**ISA-001 outcome:** Read-only assessment, **READY FOR MAINTAINER DECISION**; no normative decision, RFC acceptance, code change, or new execution test occurred. Proposed direction: version an authoritative TISC contract retaining normative register-indirect memory and flag-based/register-target branches; explicitly define scalar TXor as wrapped balanced difference; preserve frozen 0–173 and reconcile accepted extension assignments; pin the current implemented CPA semantics as a *historical experimental profile*. These are recommendations, **not accepted requirements**. Raw 13-byte instructions have no profile identifier; any semantic transition needs explicit artifact-bound profile selection and the formal breaking-change process.

**Next authorized action:** Draft/review the precise versioned TISC transition-contract RFC and maintainer decision matrix **without changing implementation or historical CPA artifacts**. After approval, separately authorize discriminating tests and one cumulative integration candidate; then preregister an H02 signed-rounding comparison against optimized binary and encoding-cost controls. Do not restart CPA execution-feasibility research.

**Evidence hierarchy:** Normative specification and governance controls decide required semantics; pinned executed artifacts decide observed historical behavior; this non-normative continuity index cannot confer acceptance, merge, or performance authority.

---

## 14. Historical Status Overlays

Preserved for audit traceability (the newest banner at the top of this file is the live operational guidance):

- 2026-12-29: [T81_STATUS_2026-12-29_V400_MAINTENANCE.md](history/T81_STATUS_2026-12-29_V400_MAINTENANCE.md)
- 2026-11-30: [T81_RESEARCH_STATUS_2026-11-30_SELF_HOSTING_SPRINTS_1_3.md](history/T81_RESEARCH_STATUS_2026-11-30_SELF_HOSTING_SPRINTS_1_3.md)
- 2026-11-23: [T81_RESEARCH_STATUS_2026-11-23_V220_POSTMERGE.md](history/T81_RESEARCH_STATUS_2026-11-23_V220_POSTMERGE.md) · [T81_RESEARCH_STATUS_2026-11-23_BY_AI_FOR_AI_COEXISTENCE.md](history/T81_RESEARCH_STATUS_2026-11-23_BY_AI_FOR_AI_COEXISTENCE.md)
- 2026-11-20: [T81_RESEARCH_STATUS_2026-11-20_MONOLITH_SPLIT.md](history/T81_RESEARCH_STATUS_2026-11-20_MONOLITH_SPLIT.md)
- 2026-11-19: [T81_RESEARCH_STATUS_2026-11-19_V210_CONSOLIDATION.md](history/T81_RESEARCH_STATUS_2026-11-19_V210_CONSOLIDATION.md) · [T81_RESEARCH_STATUS_2026-11-19_V201_DUALRAIL_FULLSTACK.md](history/T81_RESEARCH_STATUS_2026-11-19_V201_DUALRAIL_FULLSTACK.md)
- 2026-11-18: [T81_RESEARCH_STATUS_2026-11-18_V2_MCP_AIRLOCK.md](history/T81_RESEARCH_STATUS_2026-11-18_V2_MCP_AIRLOCK.md) · [V2_0_0_AUDIT_AND_HORIZON_2026-11-18.md](history/V2_0_0_AUDIT_AND_HORIZON_2026-11-18.md)
- 2026-11-17: [T81_RESEARCH_STATUS_2026-11-17_PR824.md](history/T81_RESEARCH_STATUS_2026-11-17_PR824.md) · [T81_PM_STATUS_2026-11-17.md](history/T81_PM_STATUS_2026-11-17.md)
- 2026-11-15: [T81_RESEARCH_STATUS_2026-11-15.md](history/T81_RESEARCH_STATUS_2026-11-15.md) · [Architecture Assessment](../../archive/records/audits/2026-11-15-architecture-assessment/README.md)
- 2026-11-13: [T81_RESEARCH_STATUS_2026-11-13.md](history/T81_RESEARCH_STATUS_2026-11-13.md)
- 2026-11-12: [T81_RESEARCH_STATUS_2026-11-12.md](history/T81_RESEARCH_STATUS_2026-11-12.md)
- 2026-11-10: [T81_RESEARCH_STATUS_2026-11-10.md](history/T81_RESEARCH_STATUS_2026-11-10.md)
- 2026-11-09: [T81_RESEARCH_STATUS_2026-11-09.md](history/T81_RESEARCH_STATUS_2026-11-09.md)
- 2026-11-08: [T81_COMPLETE_STATUS_2026-11-08.md](history/T81_COMPLETE_STATUS_2026-11-08.md)
- 2026-11-03: [BASE01_2026-11-03.md](history/BASE01_2026-11-03.md)
- 2026-11-02: [PR/source receipt](receipts/2026-11-02-pr678-observations.json)
