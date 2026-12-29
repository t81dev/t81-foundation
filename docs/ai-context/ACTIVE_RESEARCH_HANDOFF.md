> **Post-`#993` handoff (2026-12-29):** `origin/main` is `24742f65f` with the CI repairs, substrate kit, ARCH-003 watch, and repository refresh merged. Next: observe clean nightly CI and close CI-04. Details are in [T81_STATUS_2026-12-29_POST_PR993.md](history/T81_STATUS_2026-12-29_POST_PR993.md) and the latest session entry at the end of this file. [CURRENT_STATE.json](CURRENT_STATE.json) `selected_view` is `2026-12-29-post-pr993`.

> **Substrate CI + kit/watch handoff (2026-12-29):** `origin/main` is `cc82b445a` after `#988`. Branch `fix/substrate-ci-kit-continuity` carries CI boringness repairs (FTXUI retry equivalent to open `#991`; bounded warnings for Investigation 10A citation outages and the IBM WAF block; one automatic rerun after a hosted runner miss), the ternary substrate kit, and the ARCH-003 observation watch. C++ kit re-run locally: arithmetic surfaces pass; `str()` discrepancy unchanged. Do not thaw `include/t81/**`, lift holds, execute H05, or treat ARCH-003 as qualified. [CURRENT_STATE.json](CURRENT_STATE.json) `selected_view` is `2026-12-29-substrate-ci-kit-continuity`.

> **AI-context hygiene handoff (2026-12-13):** Branch `fix/spin-substrate-next` @ `239a4d77` (4 commits ahead of `origin/main` `b9dfa53e`). Continuity docs received factual/hold-wording hygiene without erasing dated overlays. Live hold ledger: `F01` retired STOP; `SCG-08` Option A closed / Option B unauthorized; `H01`/10A BLOCKED; `AXION-AI-001` archived/inactive; `T81-AIOPT-001` M2 retired; `DEC-004` planned-only; `TISC v1.9.0` + locks `4.0.0` frozen. **§4 “Primary Next Research Action — Read-Only Reconciliation” is demoted** (historical Oct 29 H04/CMP3 task). Current next: record this hygiene view, keep GHCR/`cli/docker` publish defect visible, and do not reopen closed ALU / Option A / H07 regimes. [CURRENT_STATE.json](CURRENT_STATE.json) `selected_view` is `2026-12-13-ai-context-hygiene`.

> **`v4.0.0` Substrate / Ecosystem Separation handoff (2026-12-11):** `origin/main` is `d9d27885` after `#980` (version locks `4.0.0`, `t81.eval-packet-verify.v1` in `SUBSTRATE_CONTRACTS.json`, release notes). `#979` (`8cc9cc53`) is the native `t81 receipt verify-packet` command and [`SUBSTRATE_ECOSYSTEM_BOUNDARY.md`](../architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md). The architecture entry points refreshed with this handoff are [`OVERVIEW.md`](../architecture/OVERVIEW.md) and [`docs/architecture/README.md`](../architecture/README.md). Tag `v4.0.0` is `d9d27885`. The GitHub release and PyPI `t81==4.0.0` are published. The GHCR push failed because `Dockerfile` still copied `tools/docker`. External consumer repositories are not created. [CURRENT_STATE.json](CURRENT_STATE.json) `selected_view` is `2026-12-11-v400-tagged`. Frozen `TISC v1.9.0` and active holds (`F01 M1–M6 STOP`, `H01`/10A `BLOCKED`, `SCG-08` Option B unauthorized, `T81-AIOPT-001` M2 `EXECUTION_BLOCKED`, `DEC-004` Horizon D planned-only) remain intact.

> **Post-`v3.0.0` Release & `v3.1.0` Engineering Wave Handoff (2026-12-08):** `origin/main` is at `affe9d59` (PR `#961` merged with `46/46` CI checks green including TLC `TernaryOSCapabilityElevation.tla`, building on `v3.0.0` tag `db5683ca`). `pyproject.toml` and `docs/governance/PUBLIC_API_LOCK.json` remain `3.0.0` (`include/t81/**/*.hpp` and `TISC v1.9.0` untouched). Verified `v3.1.0` wave: (1) `cli/cli/core/mcp_server.cpp` modularized into `cli/cli/core/mcp_internal/{mcp_json,mcp_io_jail,mcp_policy_eval,mcp_tisc_subgraph}.{hpp,cpp}`; (2) `RFC-00D8` ratified at [`spec/rfcs/RFC-00D8-mcp-compact-envelope.md`](../../spec/rfcs/RFC-00D8-mcp-compact-envelope.md) (`17/17` tools in `test_native_mcp.py`, `check_agent_synthesis_gate.py` PASSED); (3) `RFC-00D9` ratified at [`spec/rfcs/RFC-00D9-receipt-backed-capability-elevation.md`](../../spec/rfcs/RFC-00D9-receipt-backed-capability-elevation.md) with TLC-verified `TernaryOSCapabilityElevation.tla`, offline Ed25519 CLI (`grant-elevation`/`revoke-elevation`/`verify-elevation`), and ledger-counted `max_uses` enforcement in `t81.policy_preflight` + `t81.tx_commit` (`t81_rfc00d9_capability_elevation_test`); (4) bounded `DEC-004` Plane 2 `D1` advisory prototype (`t81_dec004_d1_advisory_test`); and (5) narrow `RFC-00D0` Base-81 resolver seed (`sdk/python/t81/base81_resolver.py`, `t81_base81_resolver_test`). All active research holds (`F01 M1–M6 STOP`, `T81-AIOPT-001 M2` retired/frozen, `H01`/10A `BLOCKED`, `SCG-08` Option B unauthorized, `AXION-AI-001` archived) remain intact.

> **Post-`v2.3.1` Consolidation & `RFC-00D1` v1 Acceptance Handoff (2026-12-06):** `origin/main` is at `18e72f953` after merging `#940`–`#944`, `#947` (`fuzz_mcp_jsonrpc` + smoke test), and `#948` (`RFC-00D1` v1 JSON interchange **Accepted** + retired-vs-parked hold classification). `v2.3.1` is published on PyPI (`t81==2.3.1`, native `ubuntu-24.04-arm` wheels). Issue `#723` (`H04-R03` correctness repair) is closed with documented R1/R2/R3 disposition; inactive `AXION-AI-001` draft PRs `#789`–`#791` are closed/archived; only `#555` (dual-rail AVX-512 / memory-bound kernel inquiry) remains open. Active sequential PR queue: `#945` (`quality-gate` + `ai-kms-rotation.yml`) and `#946` (`fix/seed-core-rngs`), followed by the consolidated `v2.4.0` branch (`13`-test Windows parity via `run_process_capture`, `fuzz_mcp_jsonrpc` in `ci.yml`, `t81.eval_compare` + real `25`-workflow triage trace, draft `t81.crypto_agility` / `RFC-00D4-PQC` addendum, `OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md`, `AGENT_SIDECAR_QUICKSTART.md`, and `check_status_anchor_sync.py`). Frozen contracts (`TISC v1.9.0`, `docs/governance/PUBLIC_API_LOCK.json` `v2.3.1`, `DEC-004` Horizon D planned-only) and retired/parked holds (`F01 M1–M6 STOP`, `T81-AIOPT-001 M2` retired/frozen, `H01`/10A `BLOCKED`, `SCG-08` Option B unauthorized) remain intact.

> **Unified `v2.3.1` Release-Train & `SCG-08` Campaign Option A Closure Handoff (2026-12-02):** `origin/main` reached `57fbb04c5` (`#925` `fc1c8800b`, `#931` `c08b321f8`, `#935` `f6a90d760`, `#934` `b6994753a`, `#933` `57fbb04c5`), and the `v2.3.1` release train integrates `#927` (`62f9919f7`, `.apl` path capabilities, `trit = 0` `quarantine_blobs/`, multi-file `target_paths`, top-level JSON-RPC `-32700` recovery, `t81 receipt inspect` + `t81.inspector`), `#937` (`bb70ccb10`, `t81 receipt approve`/`reject` CAS + Ed25519 custody + TLA+ `TernaryOSQuarantineResolution.tla`), `#926` (`72a185957`), `#936` (`a3c4c813b`, quarterly AI KMS keyring rotation `2026q2`/`2026q3`), `#923` (`0907daeea`), `#915` (`3acfd549e`), `#938` (`fe65bd2e6` on pre-execution authorization `24c8022a3`, ratifying [`RFC-00E1`](../../spec/rfcs/RFC-00E1-balanced-ternary-multi-precision-arithmetic-contract.md) and closing `SCG-08` Campaign Option A: **Tier 1 `H02-A` `SUPPORTED`** across $10^7$ contiguous carry steps, **Tier 2 `H02` software limb work `FALSIFIED`** across `64–1024` bits; Option B unauthorized), and `#922` (`390a6556b`, [`docs/releases/v2.3.1.md`](../releases/v2.3.1.md) & `archive/records/releases/v2.3.1/`). `PUBLIC_API_LOCK.json` and `pyproject.toml` remain at `2.3.1` (`git diff include/` empty). See [CURRENT_STATE.json](CURRENT_STATE.json) (`selected_view: 2026-12-02-v231-release-train`). Frozen `TISC v1.9.0` and active holds (`F01 M1–M6 STOP`, `SCG-08 Option B unauthorized`, `H01`/10A `BLOCKED`, `AXION-AI-001 HD01–HD06`, `T81-AIOPT-001 M2 EXECUTION_BLOCKED`) remain unchanged.

> **Earlier post-`#913` pin & `v2.3.1` snapshot (2026-11-30, at `a4df968a`):** Observed at `a4df968a` on 2026-11-30, after `#913` (`#914` was `bea04fd6`). The `v2.3.1` tag had not been pushed, so PyPI still served `t81==2.3.0`. Open pull requests at that observation were drafts `#789`–`#791`, device probe `#915`, documentation alignment `#917`, and `#919`. Holds were unchanged.

> **Post-`#912` CanonFS import denial pin (2026-11-29):** `main` was then at `8c49c6b8` (`#911` status reconcile, `#912` import denial reasons and symlink classification). Push CI for that commit completed success (`T81 Foundation CI` `#46299376715`; 40 of 43 checks succeeded, 3 experimental jobs skipped). This note does not authorize `SCG-08` Gate 2, close `H01`/10A, adopt `F01`, or change `TISC v1.9.0` / `PUBLIC_API_LOCK.json` `v2.3.0`. The prior banner's pin `67a23c166` is the parent of `#911`.

> **Post-`v2.3.0`, `H07` Closure & `RFC-00D4` Two-Agent Handoff Refresh (2026-11-29):** `main` was then observed at `67a23c166` (`v2.3.0` tagged at `be816e212`) with 100% green push and scheduled CI (`T81 Foundation CI` `#46258100225` `34/34`, `Cross-Platform Determinism Verification`, `CodeQL`, `runtime-contract`, `Format Check`), `0` open Dependabot PRs, and only the 3 governance-held `AXION-AI-001` drafts (`#789`–`#791`) open. Merged since `8aa086906`: Waves 3–5 & Milestones A–C (`#887` M3 Python SDK + `AcceleratorBackend` + 2B BitNet streaming, `#888` `DpeMcpCoordinator` + TLA+ `DpeBatchCommit` + `t81 enclave run`, `#896` Stratified AI OS Blueprint `DEC-004`, `#897` KEV/advisory fail-closed MCP gate + `t81 receipt export`, `#898` Wave 5 BitNet-2B streaming & Apple M2 dispatch receipt, `#899`/`#900`/`#903` architecture/root/state docs reconciliation, `#901` Wycheproof Ed25519 hardening + Three-Plane `ERR_PLANE_BYPASS_DENIED` + TLA+ `PlaneTransitionInvariant`, `#902` 16 archived historical research reports, `#851`/`#853`/`#854`/`#859` RFC index collision check, CI `pipefail`, SCG-08 Gate 1 reproduction record & `-Wclass-memaccess` warning fix), plus post-`v2.3.0` (`#905` `pip install t81` `stranger_proof`, `#906` reproducible `T81 v2.3.0` vs `Wasmtime 51.0.0 + OPA 1.23.0 + OpenSSL 3.6.2` benchmark closing **`H07`** as **`PARTIALLY SUPPORTED (REGIME-BOUNDED)`**, `#907` VM/JIT trace allocation optimization, and `#908`/`#909`/`#910` `RFC-00D4` offline + end-to-end jailed MCP-to-MCP two-agent receipt handoff). [CURRENT_STATE.json](CURRENT_STATE.json) updated to `2026-11-29-post-v230-h07-closed`. All frozen contracts (`TISC v1.9.0`, `PUBLIC_API_LOCK.json` `v2.3.0`) and active research holds (`F01 M1–M6 STOP`, `SCG-08 Gate 2 NO-GO`, `H01`/10A `BLOCKED`, `AXION-AI-001 HD01–HD06`, `T81-AIOPT-001 M2 EXECUTION_BLOCKED`) remain intact.

> **Post-Waves 0–4 & Phase 3 Sparse-Aware Dispatch Refresh (2026-11-26):** `main` was then at `8aa086906` with 100% green post-merge CI (`T81 Foundation CI`, `Cross-Platform Determinism Verification`, `CodeQL`, `runtime-contract`, `Format Check`) and `0` open Dependabot PRs. Merged since 2026-11-24: Waves 0–4 (`#873` H06-MEM-04 regime dispatch + Metal GPU, `#874` M1 `CURRENT_STATE.json`, `#875` docs archive/freshness, `#876` Wave 1 orphan/root hygiene, `#877` Wave 2 `docs/ai-context/history/` + `.cursorrules` dedup, `#878`/`#879` Wave 3 `CMakeLists.txt` modularization `2,322 → 326` lines + CTest `WORKING_DIRECTORY` + `x86_64` `ai_usability_eval.py` fix, `#880` Wave 4 Apple M2 `R3` `metal_min_work_ops=32M` & `R4` 8-worker cap), Workstream A (`#881` `Inference Benchmark` PR-based push flow fixing `GH006`), Workstream B (`#882` Phase 3 `R3`/`R4` `32 MiB` boundary + `metal_min_nonzero_density=0.30` sparse-aware dispatch + `8/8` `test_regime_dispatch` suites; Apple M2 `1024×4096 OUT_OF_CORE B=16` dense ternary `43.8–47.1 GOPS/s` on `R3` Metal vs 75%-sparse `INT8_Sparse128` `83.8 GOPS/s` on `R4` 8-core CPU), and Workstream C Dependabot batch (`#866`, `#868`, `#870`, `#883` atomic `codeql-action/*` `4.39.4` + `.github/dependabot.yml` group, closing `#867`/`#869`/`#871`). [CURRENT_STATE.json](CURRENT_STATE.json) updated to `2026-11-26-waves-0-4-phase3-merged`. Next queued lanes (not started on that date): M2 (persistent MCP receipt ledger) and M3 (Python SDK governed execution). All frozen contracts (`TISC v1.9.0`, `PUBLIC_API_LOCK.json` `v2.2.0`), held PR `#859` (`0b6aca82a`), and active research holds (`F01 M1–M6 STOP`, `SCG-08 Gate 2 NO-GO`, `H01`/10A `BLOCKED`, `AXION-AI-001 HD01–HD06`) remain intact.

> **Post-`v2.2.0` M1 Provider Contract Merged & H06-MEM-04 Refresh (2026-11-24):** `main` was then at `dd39decbb` (merged `#861` TernaryOS v0.2 MCP tx isolation + `ai_usability_eval.py`, `#862` TLA+ `TernaryOSTransactions` TLC CI `14,227,489` states / `0` errors, `#863` Xeon `L=64` AVX2 metrics, `#864` off-L3 `>480 MiB` DRAM sweep Run `#45328018712`, `#872` `ai_usability_eval.py` `23/23` adversarial trials + L3-vs-DRAM crossover note, and `#865` M1 provider-neutral execution contract [PROVIDER_EXECUTION_CONTRACT_v0.1.md](../research/proposals/PROVIDER_EXECUTION_CONTRACT_v0.1.md), `ProviderGovernor`, `T81VmProvider` + `ControlledProvider`, CanonFS evidence persistence, `AT-01..AT-10`, and schema conformance; `#873` H06-MEM-04 regime dispatch + Apple Metal GPU path was open & re-running CI at `f1f28d219`; `#859` then remained open/held at `0b6aca82a`; `#860` closed as superseded). [CURRENT_STATE.json](CURRENT_STATE.json) updated to `2026-11-24-m1-provider-merged`. Next queued lanes (not started on that date): M2 (persistent MCP receipt ledger) and M3 (Python SDK governed execution). All frozen contracts (`TISC v1.9.0`, `PUBLIC_API_LOCK.json` `v2.2.0`) and research holds (`F01 M1–M6 STOP`, `SCG-08 Gate 2 NO-GO`, `H01`/10A `BLOCKED`, `AXION-AI-001 HD01–HD06`) remain intact.

> **Latest `v2.2.0` & Coexistence / TernaryOS v0.2 refresh (2026-11-23):** Read [T81_RESEARCH_STATUS_2026-11-23_V220_POSTMERGE.md](history/T81_RESEARCH_STATUS_2026-11-23_V220_POSTMERGE.md) and [T81_RESEARCH_STATUS_2026-11-23_BY_AI_FOR_AI_COEXISTENCE.md](history/T81_RESEARCH_STATUS_2026-11-23_BY_AI_FOR_AI_COEXISTENCE.md) first. `v2.2.0` (`7aa734ea4`) was then live on PyPI (`31` files, CPython `3.9–3.14`) and GitHub Releases (`11` assets); `origin/main` (`b2248e457`) then added `#847`, `#858`, `#857`, `#856`, and `#855` (`#859` queued next). Reconciled with `TERNARYOS_ARCHITECTURE_v0.2.md`, `TERNARYOS_BOOT_TO_RECEIPT_CONTRACT_v0.1.md`, and `TERNARYOS_MULTI_AGENT_CAPABILITY_BUDGET_v0.2.md`: `10` accepted (`+1`) / `16` negative (`-1`) ledger constraints, `R1`/`R2` routing (`k_star_prepacked == 0`), explicit `{-1, 0, +1}` semantics (`0` strictly inert/zero-skip/unmeasured incl. `x86_64` AVX2 until `ubuntu-24.04` JSON is recorded), immutable `axion_root.apl`, `10/10` v0.2 semantics tests, `4/4` real QEMU boot-to-receipt tests, and `19/19` black-box AI-usability trials. All `F01`, `SCG-08` Gate 2, `H01`/10A, and `AXION-AI-001` holds remain intact.

> **Live queue refresh (2026-11-22):** `main` fast-forwarded to `120b8dc90` (`v2.2.0-12-g120b8dc90`, merge of PR #845). [ROADMAP.md](../ROADMAP.md) near-term row 2 (PRs #747, #748, #750) is retired: those PRs were closed unmerged. Next maintenance slice is RFC-00D1 denial-before-materialization for directory export. SCG-08 Gate 2, H01/10A, F01 M1–M6, and `AXION-AI-001` HD01–HD06 remain held. CI on `120b8dc90` had sanitizer and macOS x86_64 GCC builds still running at refresh; the prior `main` red at `c9bc4d75f` was lychee GitHub `503` responses, and lint on `120b8dc90` had already passed.

> **Latest post-`v2.1.0` operational status (2026-11-20):** Read [T81_RESEARCH_STATUS_2026-11-20_MONOLITH_SPLIT.md](history/T81_RESEARCH_STATUS_2026-11-20_MONOLITH_SPLIT.md) first. `main` at `217cc0698` cuts `cli/cli/core/main.cpp` (`11,135 → 4,107` lines into `cmd_*.{hpp,cpp}` + `help_text.{hpp,cpp}`) and `vm/vm.cpp` (`7,762 → 3,133` lines into `vm_support.{hpp,cpp}` + 6 `vm/internal/vm_*_opcodes.inc` groups), exposes `v2.1.0` Python SDK bindings + RFC-00D1 export negative tests (`7/7`), and fixes Windows CI + Intel oneAPI GPG key URL. All `F01`, `SCG-08 Gate 2`, `H01/10A`, and `AXION-AI-001` holds remain intact.

> **Latest `v2.1.0` operational status (2026-11-19):** Read [T81_RESEARCH_STATUS_2026-11-19_V210_CONSOLIDATION.md](history/T81_RESEARCH_STATUS_2026-11-19_V210_CONSOLIDATION.md) first. `v2.1.0` is tagged at `9ddeeccda` (`main` at `f25387cb7`, `PUBLIC_API_LOCK.json` synced to `2.1.0`, 18/18 governance checks passing under `pipefail`, `AI Experiments CI` green). Hardened 15-tool native MCP server, NEON+AVX2 `T81VM` Dual-Rail/`SBDR1T2D` (`t81_dualrail_sbdr_vm_test` in CTest), real-fixture `BF16`/`SBDR1T2D` Safetensors ingest, and preserved negative findings (`INT4×Ternary` 4-plane compute crossover, KV-cache tie collisions, dense VSA, M2/M5 Harley-Seal CSA-3). All `F01`, `SCG-08 Gate 2`, `H01/10A`, and `AXION-AI-001` holds remain intact.

> **Latest operational status (2026-11-19):** Read [T81_RESEARCH_STATUS_2026-11-19_V201_DUALRAIL_FULLSTACK.md](history/T81_RESEARCH_STATUS_2026-11-19_V201_DUALRAIL_FULLSTACK.md) first. `v2.0.1` is tagged at `f3b41b583` (`Python Wheels` 6/6 green); `main` (`16d083136`) adds Dual-Rail SIMD/Metal benchmarks (`89.1 GB/s`, `3.32 TOPS`), `+47%` lexer speedup, `t81.verify_subgraph` in `t81 mcp serve`, and full-stack `CanonFS → Axion → TISC → T81VM → DualRail` integration (`24k×–35k×` VM `TMatMul` speedup), while preserving all negative results and active holds (`F01`, `SCG-08 Gate 2`, `H01/10A`, `AXION-AI-001`).

> **Latest operational status (2026-11-13):** Read [T81_RESEARCH_STATUS_2026-11-13.md](history/T81_RESEARCH_STATUS_2026-11-13.md) first. Supplied Codex reviews accept bounded #779/#780 changes; both remain draft/unmerged. #782 Windows builds and required quality gate now pass at the recorded head; CodeQL and final review remain pending. Five superseded PRs closed without merge; reconcile #778/#779 and preserve dependent work. Older overlays are historical. No scientific gate, release, or merge authority is granted.

> **2026-11-12 holding-pattern overlay:** [T81_RESEARCH_STATUS_2026-11-12.md](history/T81_RESEARCH_STATUS_2026-11-12.md) supersedes older operational next-action guidance. Await independent review of draft PR #780 (BASE-PERF-00 candidate) and draft PR #779 (SCG-08 corrections). No merges, RFC ratification, or Gate 2 authorization implied.

> **2026-11-10 operational overlay:** [T81_RESEARCH_STATUS_2026-11-10.md](history/T81_RESEARCH_STATUS_2026-11-10.md) supersedes prior operational next-action guidance. SCG-08 Phase 0 is merged (#753); #745 was closed unmerged. Phase 1 remains a separately gated contract, and current stacked PRs #747/#748/#750/#751/#752 need baseline and evidence review. Preserve all historical research negatives and bounded qualification claims.

> **2026-11-09 operational overlay:** [T81_RESEARCH_STATUS_2026-11-09.md](history/T81_RESEARCH_STATUS_2026-11-09.md) supersedes the 2026-11-08 SCG-06/07 *next-action* wording below. SCG-07 Phase 6 PR #741 is merged; arithmetic F1–F7 are qualified within explicitly bounded contracts and test coverage. Next proposed work is SCG-08 Phase 0 research design only, pending Jules and independent review. Preserve older CPA/ISA/BASE findings and negative experiments.

> **2026-11-08 operational overlay:** [T81_COMPLETE_STATUS_2026-11-08.md](history/T81_COMPLETE_STATUS_2026-11-08.md) is the newest verified cross-program handoff. Its SCG-03–06 and PR #732/#733 status supersedes dated 'next action' wording below; preserve CPA/ISA/BASE historical findings. Immediate action is bounded SCG-06 evidence correction and review, not unauthorized arithmetic implementation or benchmarking.

# T81 Research Continuity — ACTIVE_RESEARCH_HANDOFF

**Document ID:** `docs/ai-context/ACTIVE_RESEARCH_HANDOFF.md`
**Version:** 1.0.3 · **Original Snapshot:** 2026-10-29T07:15:00Z · **Correction reviewed:** 2026-12-29
**Repository:** `t81dev/t81-foundation`
**Verified branch reference:** `origin/main` at `24742f65f0d1086cea037337e4a5e4b6f55cd72b` (2026-12-29; tag `v4.0.0` remains `d9d27885`)
**Status:** Non-normative, dated research handoff; not an experiment authorization or live monitor

---

## 1. Operational Snapshot

### Current Research Boundary
T81 is studying representation advantage (Track R), bounded deterministic/policy execution (Track F), and auditable AI research method (Track M). The components and reported tests have different maturity levels. Software ternary emulation results do not establish universal hardware conclusions.

### Investigations and PR Status (checked 2026-10-29)

| Investigation / PR | Evidence status | Next gate |
| :--- | :--- | :--- |
| **H04-R02 adaptive representation** | **Completed packet reported** in [HANDOFF](../../research/experiments/h04_r02_adaptive_representation/HANDOFF.md), [RESULTS](../../research/experiments/h04_r02_adaptive_representation/RESULTS.md), and code/oracle under `experiments/h04_r02_adaptive_representation/`. The packet gives a conditional negative result when binary-encoded trit costs and adaptive binary controls are considered; **not independently rerun in this update**. | Verify the existing packet and exact assumptions; do **not** rebuild the completed four-arm experiment. |
| **CMP3 #632–#637** | **Open/unmerged** overlapping protocol and harness PRs. #634 head `21095d65cc0c849f5a6f2599a962cbce032b5cea`; #635 `b37005ceda6a3f4349ec9027b2a9be84ea176aa9`; #637 `1a71733cdd266a34a174d13185c78e5b6a07c68e`. Divergent protocol blobs and incomplete preflight remain. | Reconcile protocol ancestry, code parity, statistics and withdrawn 10A claims before an acceptance decision or confirmatory execution. |
| **Accountable computation / Baseline-X** | A [local precursor](../../examples/governance/accountable-computation/REPORT.md) was tested, but **no complete Wasmtime/OPA comparison**. Draft RFC-00D4, protocol/CI assumptions and [CLM-03/04](../../research/experiments/research_001/CLAIM_REGISTER.md) remain unresolved. | Separate actual local results from planned conventional baseline and authorization claims. |
| **Track F determinism tax** | A useful possible cost study, **not confirmed active/approved** by this handoff. | Check owner priority, exact comparators and accepted scope before scheduling. |
| **PRs #565/#566** | Historical governance records require fresh head/CI reconciliation. | No activation or merge inference from old status badges. |

---
## 2. Current Blockers

> **Live blocker (2026-12-29):** The CI repairs from PR `#993` are on `main`. Clean nightly runs still need to be observed before CI-04 closes. The entries below are dated 2026-10-29 history.

### Scientific Blockers
1. **Missing Matched Semiconductor Characterization Data (H01 / Inv 10A):** Physical evaluation remains blocked due to unavailable cell area, switching energy, and noise margin data for 3-state silicon devices.
2. **H04 Verification & Interpretation:** The existing H04-R02 packet reports four-arm metadata, transition and conversion accounting. Check its independent oracle and cost-unit choices before treating its reported conditional result as a general H04 closure or initiating new traces.

### Engineering Blockers
1. **Windows PATH Quote Parsing:** CLI tools executing subprocesses on Windows must trim surrounding quotes from environment PATH entries before passing strings to `std::filesystem::path`.
2. **Compiler Reference Warnings:** Dangling reference warnings in `examples/research/validated-descriptors/runner.cpp` line 144 under Apple Clang require cleanup.

---

## 3. Unresolved Architectural Contradictions

1. **Software Compression vs CPU Execution Speed:** In the historical cache-resident packed 2-bit ternary AVX2 matrix-vector benchmark, **12.91 GFLOP/s** versus **17.15 GFLOP/s** for native INT8 AVX2 means ternary reached **75.3%** of binary throughput (binary approximately **32.8%** faster); 2-bit packing reported a $75\%$ footprint reduction. These are bounded workload results, not general radix claims.
   *Resolution:* Retain 2-bit packing strictly for storage/interchange while treating CPU software arithmetic speedup as falsified.
2. **Custom VM vs Runtime-Agnostic Governance:** [Research Protocol 001](../../research/experiments/research_001/RESEARCH_PROPOSAL.md) specifies a Wasmtime/OPA comparator, but the [precursor report](../../examples/governance/accountable-computation/REPORT.md) tested different local A/B/C arms. The observed B-arm authorization failures (90/150 negative requests) must remain visible.
   *Unresolved:* Equivalence or necessity cannot be concluded until the actual conventional comparator, identical threat model and [draft RFC-00D4](../../spec/rfcs/RFC-00D4-accountable-decision-bundle.md) conformance obligations are tested and accepted.

---

## 4. Primary Next Research Action — Read-Only Reconciliation

> **Demoted (2026-12-13):** Section 4 below is retained as dated 2026-10-29 history. It is **not** the live primary next action. Prefer the newest top banner and the `selected_view` in `CURRENT_STATE.json`.

### Action
**Reconcile the completed H04-R02 evidence and the competing CMP3 protocol/harness revisions before selecting another experiment.** *(Historical.)*

### Scope and Inputs
1. Pin the current `main` SHA and exact PR heads; check acceptance records, not PR-body words such as FROZEN or READY.
2. Inspect H04-R02 [HANDOFF](../../research/experiments/h04_r02_adaptive_representation/HANDOFF.md), [RESULTS](../../research/experiments/h04_r02_adaptive_representation/RESULTS.md), oracle and raw outputs. Report tested conditions, modeling assumptions, independent-run status and any contradictions; do not reconstruct H04-R02.
3. For CMP3, compare the protocol blobs in #634/#635/#636/#637 with the actual harness code, independent oracle, equivalent binary controls, PMU counters and decision thresholds. Audit the candidate design for reintroduced 10A numerical claims withdrawn by [corrected 10A](../research/INVESTIGATION_10A_PHYSICAL_STORAGE_EVIDENCE_ASSESSMENT.md).
4. Return one evidence-pinned recommendation to the maintainer: accept a precise bounded review task, leave the experiment blocked, or select a distinct new falsifier.

### Acceptance and Stopping Criteria
- **Deliverable:** One source/commit-pinned discrepancy table separating reported, independently inspected and independently executed evidence, plus a single human decision gate.
- **Stop:** Protocol ancestry or source identity unresolved; missing equality of binary controls; no trustworthy raw artifacts; invalid threshold semantics; unavailable required PMU; or missing maintainer authorization.
- **Not authorized by this index:** New benchmark execution, branch protection changes, RFC acceptance, protocol edits after seeing measurements, production activation, or merge.

---
## 5. Explicitly Deferred Work

- **Bare-Metal Kernel / TernaryOS:** General-purpose bare-metal OS development is deferred until Layers 1–4 of DAIOS ([RFC-00D2](../../spec/rfcs/RFC-00D2-daios-target-architecture-and-sequencing.md)) are fully stabilized.
- **Base-81 TCP/IP Stack ([RFC-00D0](../../spec/rfcs/RFC-00D0-base81-aware-tcp-ip-stack.md)):** Deferred to design-led status; restricted to narrow resolver prototypes.
- **Fourth Bounded AI OS Composition:** Expanding the protected bounded family beyond `assess-fixed`, `route-fixed`, and `classify-fixed` is deferred.

---

## 6. Template for Next Session Update (Append-Only Log)

When completing a research session, append a new entry using this standardized template:

```text
================================================================================
DATE / SESSION: YYYY-MM-DD / Session Name
REPOSITORIES AND PINNED COMMITS: t81-foundation@<commit-sha>
QUESTION OR HYPOTHESIS TESTED: [H01-H08 identifier and formal question]
EVIDENCE EXAMINED: [file paths, CTest IDs, log outputs, datasets]
WHAT WAS REPRODUCED: [Tier A reproduced benchmark or test outputs]
WHAT WAS ONLY REPORTED OR MODELED: [Tier B/C/D claims inspected or modeled]
RESULT / NEGATIVE RESULT: [Explicit scientific outcome and verdict]
KNOWN DEFECTS / CONFOUNDERS: [Identified confounders or test failures]
OPEN PRS AND CI STATUS: [Branch heads and PR review status verified via git]
NEXT SINGLE ACTION: [Concrete next falsifiable task]
STOPPING CRITERION: [Explicit halt condition]
================================================================================
```

---

## 7. Canonical Session Log (Append-Only)

```text
================================================================================
DATE / SESSION: 2026-10-29 / AI Research Continuity System Construction
REPOSITORIES AND PINNED COMMITS: t81-foundation@f6d4d680709c5c6c98b305628e04346f5ef61620
QUESTION OR HYPOTHESIS TESTED: Construction of durable 6-document research continuity package in docs/ai-context/ covering H01-H08, TISC ISA, Axion, CanonFS, and DAIOS (RFC-00D2).
EVIDENCE EXAMINED: docs/HANDOFF.md, HYPOTHESIS_REGISTER_v1.json, LINEAGE.md, MASTER_CONTINUITY_CHARTER_v1.0.md, RFC-00D2, T81_FULL_REASSESSMENT_2026-10-25.md.
WHAT WAS REPRODUCED: Created docs/ai-context/ (START_HERE.md, RESEARCH_IDENTITY.md, SYSTEM_ARCHITECTURE.md, EVIDENCE_AND_FINDINGS.md, DECISIONS_AND_GOVERNANCE.md, ACTIVE_RESEARCH_HANDOFF.md). Verified relative links, H01-H08 exact statements, and bash governance checks.
WHAT WAS ONLY REPORTED OR MODELED: Historical Hanoi CWEB probes (422/547 add, 140/201 mult failures) and Inv 10A storage characterization block inspected.
RESULT / NEGATIVE RESULT: Continuity package established. Software CPU ternary arithmetic re-confirmed as FALSIFIED and FROZEN for execution speed.
KNOWN DEFECTS / CONFOUNDERS: MatVec 2-bit packing saves 75% memory footprint but incur SIMD VPSHUFB decode instruction tax in L1/L2 cache.
OPEN PRS AND CI STATUS: Main branch clean. PR #565/#566 under review (CodeQL pass, NOT READY). PR #634 merged.
NEXT SINGLE ACTION: Execute Experiment H04-R02 (Four-Arm Exact Trace Ledger & Crossover Analysis).
STOPPING CRITERION: Halt if adaptive ternary yields higher total cost than adaptive binary across parameter sweep.
================================================================================
```

### Correction appended 2026-10-29 (documentation review; no experiment rerun)

The preceding session entry is preserved verbatim as historical author-reported text, **not independently verified**. Its assertions that PR #634 was merged and that H04-R02 still needed construction are contradicted by the checked GitHub head and the existing H04-R02 packet. Likewise, the Baseline-X claim of completed Wasmtime/OPA equivalence is unsupported by the cited precursor.

```text
DATE / SESSION: 2026-10-29 / PR #638 continuity correction
REPOSITORIES AND PINS: t81-foundation main f8ac77159ded2c4b93f4cc83abd48f6f35655468; PR #638 initial head 020af6c2c808e0280b238719abbfc6dd8be1ab61
QUESTION: Correct continuity authority, draft-RFC status, Baseline-X evidence, H04-R02 handoff and reproduction paths.
EVIDENCE INSPECTED: RFC-00D2; RFC-00D4; experiments/research_001/CLAIM_REGISTER.md; examples/governance/accountable-computation/REPORT.md; experiments/h04_r02_adaptive_representation/{HANDOFF,RESULTS}.md; exact PR metadata and experiment CMakeLists.
INDEPENDENTLY RAN: No code build, benchmark, or experimental verifier in this documentation correction.
RESULT: H04-R02 packet already exists (conditional source-reported outcome); CMP3 #634-#637 remain open/unmerged; full Wasmtime/OPA deployment comparator has not been established by the precursor.
CORRECTIONS: RFC-00D2 and RFC-00D4 draft; source-observed behavior does not override accepted normative contracts; experiment executable paths corrected.
NEXT SINGLE ACTION: Read-only H04/CMP3 evidence and protocol reconciliation, then obtain maintainer decision.
NO-AUTHORITY ACTIONS: No experimental measurement, security/policy activation, RFC acceptance or merge.
```


---

## 8. Operational update — 2026-10-29, PR reconciliation and governance validation

**Authority:** Non-normative, append-only operational correction. This section supersedes *current-status descriptions* in Sections 1 and 4 where they conflict, but does not erase historical entries, change canonical H01–H08, accept RFCs, or authorize experiments. GitHub PR states were rechecked on 2026-10-29; recheck before acting.

### CMP3 reconciliation

- **Closed without merge:** [#632](https://github.com/t81dev/t81-foundation/pull/632) (same single-file Git blob as #633), [#635](https://github.com/t81dev/t81-foundation/pull/635) (sole document preserved byte-identically at `experiments/cmp3_decision_advantage/protocol/ORIGINAL_PR635_PROTOCOL.md` on `main`), [#636](https://github.com/t81dev/t81-foundation/pull/636) (obsolete, unexecuted prototype), and [#637](https://github.com/t81dev/t81-foundation/pull/637) (integrated/superseded implementation). Closure comments retain rationale and source identities.
- **#637 full changed-path identity comparison:** 83 paths inspected against `main`: 80 identical Git blobs; three differing paths: `experiments/cmp3_decision_advantage/benchmark.cpp`, `experiments/cmp3_decision_advantage/inspect_assembly.py`, and `experiments/cmp3_decision_advantage/evidence-r1-publication/provisional/PROVISIONAL.patch`. All 83 paths exist on `main`. The three differences require preserving newer integrated corrections rather than merging the old PR head. Git blob identity is not scientific validation.
- **Still open:** #633 and #634 retain distinct historical protocol revisions; do not close as duplicates without content-level preservation evidence.
- **Integrated corrective lineage:** #642, #643 and #644 are merged. CMP3/r1 **measurement remains unauthorized**; the historical trusted-runner and PMU restrictions must be checked in the authoritative protocol and evidence before any execution. Do not claim a ternary advantage.

### Governance stack and acceptance

- **Open dependency chain:** #574 → #575 → #576 → #577; #578 → #579 → #580 is a separate investigation/preparation chain stacked above #577. #617 is a read-only acceptance report based on #577; #622 is a separate V01 regression PR, currently nonmergeable at review. None is authorized for merge or policy activation by this handoff.
- **#574:** retained reproduction reports 24/24 agreement for Bash `pipefail` propagation, exposing 13 masked validator failures; its hosted T81 Foundation CI failed even though CodeQL and several other workflows passed.
- **#577 / #617:** author-generated receipts report **18/27 pass, 9/27 fail**; these are *not* independent re-execution. Seven primary unresolved areas are root-layout authority, translations, docs layout, public API lock, spec/code mappings, README component-status rows and RFC lifecycle metadata. Aggregate docs-governance and a second translation check account for the other failures. The only head-associated hosted workflow found for #577 was QEMU x86 success; this is not a complete quality-gate or CodeQL acceptance.
- **#580:** typed root contract, draft RFC-0057 and validator prototype remain inactive. Do not auto-approve root entries, update API locks, change RFC statuses, weaken validators, or modify branch protection to force green CI.
- **#614:** dedicated skill-policy boundary workflow reported failure; Ubuntu fake-backend job passed while macOS job was cancelled. Neither a cross-platform pass nor a Linux assertion failure may be inferred. Review comment was posted.

### Next single authorized action and stop condition

**Next action:** Independently validate the exact #577 cumulative head `b6a20706b3b37eebbfb5ab0293a88306a3dae29a` against a freshly pinned `main`, using the *original 27-command inventory* and complete regression suites. Capture each command, exit code, stdout/stderr, environment, Git SHA and auditor attribution; obtain complete trusted hosted Linux CI and CodeQL results. Report deviations from the 18/9 historical receipt. Keep failures and skipped checks visible.

**STOP / HUMAN DECISION:** Any proposed fix that redefines root authority, changes public API lock, edits accepted RFC or RFC status, relaxes required checks, rewrites historical evidence, or grants performance/measurement authority requires separate explicit maintainer approval. No new PR, CI automation, merge, measurement, or branch-protection change is authorized by this documentation update.

**Evidence tier:** PR status, changed-file lists and Git blob comparisons were inspected through the GitHub connector (Tier B for source identity). Reported validation outcomes and historical tests are Tier C until independently executed on pinned source. This update performed no build, benchmark, PMU run or 27-command validation.

---

## 9. Operational reconciliation — 2026-10-31

**Authority:** Newer non-normative snapshot appended without removing the historical Section 7 log or October 29 instructions. Checked GitHub `main@f775680aba7db200691c0f4e2a3174b0e7e51581`; future readers **must refresh** the PR heads, checks and maintainer authorization before acting. No build, code benchmark, scientific oracle or sanitizer was executed in this documentation update.

### Current parallel workstreams

**A. Research archaeology / evidence classification.** [PR #651](https://github.com/t81dev/t81-foundation/pull/651) is open/unmerged at `caf9b3fcf1d39d65d51af5311c729f705581f56f`. [PR #653](https://github.com/t81dev/t81-foundation/pull/653) is open/unmerged at `2229abf23b5f8618eca7a532e71966b32e79eb98`. #653 aims to correct #651; do not merge both overlapping inventories independently. This session directly inspected #653 `CLAIMS.jsonl`: `CLM-003` still says there is no AT advantage under symmetric metadata scaling despite the corrected H04-R02 conditional `boundary_oscillation` model result `AT=1210 < AB=1250`, `r=1.60`, reported crossover `5/3`, and non-equivalent native capacities. Classification D methodological limits remain; hardware/general advantage is not proven. Independently inspect `HISTORY.jsonl`, `tools/archaeology_classifier.py`, `FILES.jsonl`, generated summaries and regression tests before accepting any Tier A claims. **Status: SEMANTIC ACCEPTANCE BLOCKED** until provenance and conditional-result tests pass.

**B. ADM-2 engineering recovery.** [PR #652](https://github.com/t81dev/t81-foundation/pull/652) is open/unmerged at `e2e5a25b17ab37198e5fe2d53b68792963fd088f`. Codex reports unpublished local repair branches: A `repair/adm2-baseline@0c22ac323484e37cc85f95201bd4dc01729dedb4`, direct child of main; B `repair/adm2-m1@826887b40c62de9c6c903f319bbfbe905baa9911`, stacked after A. Codex-authored report `ADM2_BASELINE_RECOVERY.md` records focused host macOS ARM64 CTests, full C++20/C++23 engine TU compilation, queue TSan/ASan/UBSan and `SnapshotRef` source-compatibility checks; not independently replayed here. Local baseline/A/B API-lock and architecture-discovery failures were reported as inherited; platform checks Linux/Windows remain unexecuted on the candidates. The inherited worker remains functionally blocked (`start()` / `stop()` lifecycle state; double dequeue; single-request fallback re-enqueue), so do not claim inference runtime execution or authorize activation. **Status: LOCAL ENGINEERING ACCEPTANCE REPORTED; PUBLICATION/INTEGRATION HOLD.**

**C. Governance / SDK status.** [#649](https://github.com/t81dev/t81-foundation/pull/649) draft/unmerged at `3a28eae9c11bbd18b09b71509fa7f74e0584bc24`; [#650](https://github.com/t81dev/t81-foundation/pull/650) draft/unmerged at `137faac2830f9f21b66667a3cb103df79b550e0d`. No RFC-00E9 acceptance, public API-lock revision, required-check relaxation, or merge is granted.

**D. Scientific boundaries.** H01 Investigation 10A: **PHYSICAL EVALUATION BLOCKED — MATCHED CHARACTERIZATION DATA UNAVAILABLE**. H04-R02: conditional abstract-cost AT result survives corrected accounting at a specific parameter; original methodological verdict Classification D. CMP3/r1: no new trustworthy PMU/trusted-runner authorization or measurement is established by this update. Preserve all historical negative results and scope labels.

### Bounded next actions and stopping conditions

1. **Jules / research archaeology:** Fix #653's CLM-003/HISTORY inconsistency; eliminate any path-based Tier A promotion, require pinned execution receipts, regenerate records deterministically, add numerical and provenance regression tests. Stop before merge; obtain independent review of the actual final head.
2. **Codex / ADM-2:** Audit exact A/B parent-to-child diffs, test registration and evidence receipts; run approved Linux and Windows checks and attribute failures against pinned baseline. Prepare stacked draft publication only after maintainer authorization; preserve #652 history. Worker lifecycle repair must be a separate bounded task with a failing test first.
3. **Maintainer:** Decide independent PR disposition and whether to approve separate publication. No automatic RFC acceptance, governance activation, API-lock regeneration, performance measurement, or protected branch operation.

### Session receipt (non-experimental)

```text
DATE / SESSION: 2026-10-31 / AI context operational reconciliation
PINNED MAIN: f775680aba7db200691c0f4e2a3174b0e7e51581
PR HEADS CHECKED: #651 caf9b3fc; #652 e2e5a25b; #653 2229abf2; #649 3a28eae9; #650 137faac2
SOURCE INSPECTED: docs/ai-context/*; #653 CLAIMS.jsonl; Codex-authored ADM2_BASELINE_RECOVERY.md supplied in chat
EXECUTED BUILD / ORACLE / BENCHMARK: none
RESULT: Updated non-normative status and evidence boundary; no change to scientific or governance authority
NEXT ACTION: independent source-level #653 acceptance review, separate A/B portability and publication gates
STOP: no merge, no RFC acceptance, no protected check changes, no measurement authorization
```

---

## 2026-10-31 handoff delta — ADM-2 candidate report

**Source:** subsequent operator-provided local development report; not independently fetched from GitHub. Two candidates were prepared but neither pushed nor merged:

| Candidate | Local branch | Reported final commit | Reported validation |
| --- | --- | --- | --- |
| A: baseline maintenance | `repair/adm2-baseline` | `0c22ac323484e37cc85f95201bd4dc01729dedb4` | 2 selected macOS ARM64 CTests |
| B: ADM-2 M1 | `repair/adm2-m1` | `826887b40c62de9c6c903f319bbfbe905baa9911` | 5 selected macOS ARM64 CTests |

A follows pinned baseline `f775680aba7db200691c0f4e2a3174b0e7e51581`; B reportedly has two commits after A. The engine translation unit reportedly compiles. **No independent inspection, cross-platform validation, push, merge, activation, or performance measurement is established.**

**Next action:** obtain the local branch diffs and test receipts; compare against fresh `main` and accepted contracts. Keep CMP3/H04 research reconciliation distinct from ADM-2 engineering, and do not relaunch completed experiments. Earlier sections retain their explicitly dated October 29 status, not a claim about current live PR state.

---

## 2026-10-31 research assessment and integration handoff (dated; refresh before action)

**Primary research deliverable:** Complete the comprehensive T81 scientific/architectural report with commit-pinned evidence, historical lineage, hypothesis-by-hypothesis results, negative findings, comparative limitations, AI-assisted research methodology, and a prioritized decisive-experiment agenda. A provisional assessment exists outside the repository, but is **not** an independently audited publication. Do not delay drafting for unrelated CI maintenance; do not publish unverified counts as final.

**PR #658 — H04-R03 Phase B:** Deterministic correctness accepted at `983e258ed4b57b4cd6e010f036c1eb8656856e88`; current head observed `0a48054510e79e753d5152ccb3f9f130c17bbafd`. The reported integration gate is **BLOCKED** by broader required CI failures, attributed in an operator report to baseline fixture, Windows CMake, GCC GoogleBenchmark, macOS toolchain, and sanitizer issues. See [integration-only directive](https://github.com/t81dev/t81-foundation/pull/658#issuecomment-6552858759) and [separate CI maintenance directive](https://github.com/t81dev/t81-foundation/pull/658#issuecomment-6552913472). Those comments authorize neither a merge nor Phase C. Do not reopen accepted scientific correctness to resolve unrelated CI.

**PR #660 — baseline research inventory:** Head observed `114a5ef82960366d2326dc8d404ef4fcbe3da4ff`, open/unmerged. Independent Codex review of the earlier `aa8fe207ceacfc08dd0364cd48c6bd8a612d44a7` returned substantive findings; [six-item correction directive](https://github.com/t81dev/t81-foundation/pull/660#issuecomment-6552761518) is outstanding as of this snapshot. Treat RFC/capability/benchmark counts and evidence tiers as provisional pending final-SHA review.

**H04-R03 historical status (as of 2026-11-02):** Candidate A implementation and correctness validation were reported; PRs #679/#680 were open and Phase C was not authorized. A 2026-11-06 repository check found both PRs merged, which does not by itself authorize performance measurement. Refresh live authorization before relying on this dated snapshot.

**Workstream separation:** (1) scientific report and primary-source citation audit; (2) PR #660 evidence-inventory corrections; (3) separate baseline CI maintenance to unblock #658. None automatically authorizes the others. Preserve negative results and existing research scope. **No merge, benchmark, Phase C, protection bypass, or production claim is implied.**

**Next AI-instance action:** Refresh main/PR heads and CI, read the canonical register and primary experiment packets, then advance the comprehensive report without inventing independent reproduction or re-running completed investigations by default.

---

## 2026-11-01 AIOPT-001 M2 handoff — latest inspected GitHub snapshot

| PR | Role | Inspected head | Disposition |
| --- | --- | --- | --- |
| [#665](https://github.com/t81dev/t81-foundation/pull/665) | M1 correctness candidate | `e113e75f9bbbcc3ed0cc75f1ed15ff188ee062db` (earlier observation) | Local correctness evidence; independent acceptance not established |
| [#669](https://github.com/t81dev/t81-foundation/pull/669) | M2 adversarial design assessment | `30bef63a433f95c8be7356a75d8f6971255b569a` (earlier observation) | Merged assessment, **not** experiment authorization |
| [#671](https://github.com/t81dev/t81-foundation/pull/671) | B/C decision and S/A/T separation | `8892d094b6ec62728eb783cd7fb735cf3d57de5f` | Open/draft; recommendation only |
| [#672](https://github.com/t81dev/t81-foundation/pull/672) | Revised polynomial protocol | `13e1828cc4f6cbeba1b37c18345eb68a5da98147` | Open/draft; workload **unaccepted** |
| [#673](https://github.com/t81dev/t81-foundation/pull/673) | Codex independent protocol audit | `b8ab59ccb8183db9476d47259bd43de1ea34522a` | Open/draft; `PROTOCOL_REVISION_REQUIRED`, seven P1 blockers |
| [#674](https://github.com/t81dev/t81-foundation/pull/674) | Jules adversarial workload critique, qualified | `4ab1fca95a8747d33d414d3e59fe8ed014c105f7` | Open/non-draft; polynomial redesign proposed, not validated |

**What changed:** Original #672 encode/store/decode/reduce `(sum, nonzero_count)` task was challenged because input inspection can compute outputs and bypass the intended consumer. The revised proposal evaluates exact signed-trit coefficient polynomials modulo `2^64`, but sparse exponentiation versus Horner introduces an algorithm/representation confound. The draft now separates S (causal representation choice), A (algorithm routing), and T (genuinely ternary-specific mechanism). The latter has **no approved experiment**. Even at 5% density, proposed sparse payload can exceed two-bit packed payload for the earlier lengths, so no format crossover or speedup is guaranteed.

**Open gates:** Choose whether M2 is bounded S/A research or deferred pending a T hypothesis; justify a real producer/consumer lifecycle; separate format from algorithm comparisons; freeze a trace, selectors, byte grammar, hardware, statistical method and practical threshold; independently clear seven P1 findings; reconcile M1; obtain explicit commit-scoped authorization. Do not implement, benchmark, merge, or claim radix superiority from these draft documents. These observations are dated; refresh actual GitHub heads and CI.

---

## 2026-11-05 CPA-001 through CPA-005 Research Handoff & Architecture Baseline

### 1. Established Reality: Bounded Cross-Profile Implementation Works
**Future AI research agents must NOT be asked to re-establish or re-verify whether the bounded cross-profile implementation works.**
The CPA-004 experimental campaign established that:
- The 351-byte canonical program (SHA-256 `b0649777...`) executes across 24 instructions and halts deterministically (PC=27, SP=283).
- Hosted T81VM and freestanding Axion OS (AArch64 QEMU post-`ExitBootServices`) match the separately derived mathematical oracle at **all 25 observation boundaries** across registers, memory words, flags, and system registers.
- All checks pass cleanly under `NDEBUG` on the tested snapshot base `803075e9f7e36ed4b5318a8d2ddaacf62ae0a7e4` (committed in `origin/experiment/cpa004-freestanding` at `b803bf916a1b1e44129f3a07abf96fa6103c51fc`).

### 2. What Remains Unproven & Active Research Questions
1. **Full ISA Conformance:** CPA-004 covers an admitted subset of 17 instructions on signed 64-bit integer values and scalar trits. It does not validate arbitrary big integers, floating point, fraction, vector/tensor operations, or the remaining 157+ opcodes.
2. **Four Preserved Normative Discrepancies:**
   - *Memory addressing:* Direct immediate address in implementation/semantics vs register-indirect `R[RS]` in `spec/tisc-spec.md`.
   - *Branch target & condition:* Direct target + R[B] zero-testing in implementation/semantics vs register-indirect + FLAGS in `spec/tisc-spec.md`.
   - *TXor interpretation:* Wrapped balanced difference `((lhs - rhs + 1) % 3) - 1` vs ambiguous "Sum" label.
   - *Opcode inventories:* 174 capability-frozen opcodes vs 209 registry entries vs 244 named C++ header opcodes (with undefined opcodes 221–223 and 247–255).
   *Directive:* Preserve these discrepancies; do not silently normalize or resolve them without explicit RFC approval.
3. **Comparative Advantage:** Execution correctness across dual profiles is an engineering milestone (Track F). It does **not** prove ternary superiority (Track R). H01–H08 remain open research questions requiring matched, rigorous binary controls.

### 3. Current Git & PR Status
- Pinned test base: `803075e9f7e36ed4b5318a8d2ddaacf62ae0a7e4`.
- Current `main`: `ea6d031a8117341fe03013cc9d5473de1b07727d`.
- PR #709: **Open draft PR (unmerged)**; head `b803bf916a1b1e44129f3a07abf96fa6103c51fc` (`experiment/cpa004-freestanding`), base `ea6d031a8117341fe03013cc9d5473de1b07727d`.
- CPA-005 baseline: pinned on `origin/experiment/cpa005-integration-base` (commit `f7e089590020508077607580da271b6570fa8f60`, integrated tree `70734fd5bcfe06978cea13b4d2d595d4dda71a12`).
- PR #707: Open unmerged PR (CPA-002 opcode conformance repairs).
- Working branch: Must preserve tested boundaries and avoid unauthorized merge operations.

### 4. Primary Next Actions for Incoming Agents
1. Treat bounded dual-profile TISC execution as an established foundation; build on it rather than re-litigating it.
2. Advance the resolution of the four normative ISA discrepancies via formal specification drafts and maintainer review.
3. Advance Track R comparative hypotheses (e.g., H04-R03 Candidate A Phase C gates, BASE-01 physical Linux prerequisites) without conflating software emulation correctness with physical hardware advantage.

---

## 2026-11-05 CURRENT HANDOFF — CPA-006 complete; ISA-001 awaiting maintainer decision

**This is the newest operational handoff.** It supersedes earlier *current-status and next-action* sections, while preserving their historical reports and source pins.

### Established and bounded
- T81's implemented historical TISC profile has a working hosted T81VM and separate freestanding AArch64 QEMU evaluator after `ExitBootServices`. CPA-004/005: canonical 351-byte program, 24 executed instructions, 25 matching observation boundaries.
- CPA-006: **PASS — BOUNDED CONFORMANCE** for 19/19 frozen-oracle cases; 57 hosted runs and 57 fresh QEMU boots; 1,190 validated state records; Halt, runtime trap, admission rejection and budget exhaustion. See [committed acceptance report](https://github.com/t81dev/t81-foundation/blob/514fa17cf5629a7aea9ebb1b035f01f3ef7687f3/experiments/cpa006/README.md). Do not claim full ISA conformance, independent-person replication, a complete OS or ternary-vs-binary performance advantage.
- ISA-001: read-only source/lineage and normative-vs-implemented audit, **READY FOR MAINTAINER DECISION**. No implementation changes or new conformance executions. Its recommended normative interpretation is *not approved*.

### Pinned GitHub integration snapshot (2026-11-05)
| Surface | Observed identity and status |
|---|---|
| `main` | `7afa4f1a424be6c65fab28f8e5bcf4fddc3ef762` (PR #711 continuity refresh merged) |
| PR #707 | Open, independent opcode matrix test repair; head `55223cbd3ee29b5391e151197fe6eee1b8889452` |
| PR #709 | Open draft CPA-004 evaluator; head `b803bf916a1b1e44129f3a07abf96fa6103c51fc` |
| CPA-005 integration snapshot | `f7e089590020508077607580da271b6570fa8f60`, tree `70734fd5bcfe06978cea13b4d2d595d4dda71a12` |
| PR #710 | Merged into **experimental integration branch, not main**; merged result `514fa17cf5629a7aea9ebb1b035f01f3ef7687f3`, tree `f8f01f58901bfd9a57446a97df98bb8d481da022` |

### Outstanding semantic decisions
1. Direct-address implemented memory vs normative register-indirect memory.
2. Immediate target / register-tested JZ/JNZ vs normative register-target / FLAGS branch semantics; LLVM/MLIR lowering diverges as well.
3. Scalar TXor implemented wrapped difference vs ambiguous documentary 'XOR / Sum'.
4. Core freeze 0–173, registry/header extension assignments and TVecSub/SWAR collisions.
**No recommendation is accepted by implication.** Preserve historical CPA binaries and evidence; do not reinterpret raw 13-byte records without artifact-bound version selection.

### Primary next action — T81-ISA-002 (documentation and maintainer review only)
Draft a **versioned authoritative TISC state-transition RFC** with exact operands, tags, FLAGS, PC, traps, side-effect ordering, opcode manifests, profile selection and migration consequences. Present decision points and obtain explicit maintainer approval. Do not change production VM, freestanding evaluator, compiler lowering, tests, frozen CPA artifacts, or branches as part of the RFC drafting task.

**After approval only:** authorize discriminating successor conformance tests and one cumulative main-integration candidate (CPA-004 + CPA-006; handle #707 separately). Then consider a separately preregistered H02 signed-rounding comparison with optimized binary and representation-conversion controls.

### Handoff rules
Do not restart feasibility experiments, silently resolve the spec, claim merged-to-main status from PR #710, overwrite negative research, or confuse verified content hashes with independently replicated execution. Refresh GitHub PR tips and main before any subsequent action.


## 2026-11-17 selected-PR reconciliation — PR #824 integrated, operations STOP

Read the [dated reconciliation](history/T81_RESEARCH_STATUS_2026-11-17_PR824.md),
[new observation receipt](receipts/2026-11-17-pr824-reconciliation.json) and
[validation record](receipts/2026-11-17-pr824-validation.md). Fresh main is
`ab15820a2dd8ebcadde0efecf1fbb0d43b57d3f9`; the #824 reviewed plan at
`f803e15ebcf4896fc70608cb11d69505134e5578` is integrated without byte changes.
PR #823 at `52604ee1d4b7d90f69b19651a942f68dd5653183` remains a separate
draft/unmerged morning report, with independent review unverified here.
User-reported Gemini review and human documentation-only merge authorization
are attributed as such, not authenticated by hashes or the Codex bot review.

**F01-HOST-BOLQ-v1 NOT ADOPTED; residual risks NOT ACCEPTED; M1–M6 STOP;
`linux_relock_required=true`.** Operative protocol SHA-256
`d48aeedc924cf505cab8a7fed316fc84d8f2c259dd502fd1d0a7fe8432f05de3`, legacy
qualification semantics and original PR #812 UNSUPPORTED finding remain intact.
M2–M4 require renewed joint review/co-pinning after any component change; M5
implementation and H0–H5 each need their own applicable authorization; H6
remains outside M5. Preserve 49,408 suite states, F254/256 and separate
1 GiB / 921 MiB proposed provisioning storage with no A–F storage transfer.
All prior observations, research/release holds and no-reset/no-retry rules
remain historical evidence or applicable constraints. No new scientific result,
repository-wide inventory or operational GO is recorded. Next: independent
Gemini review of this documentation-only reconciliation.

---

## 2026-11-18 v2.0.0 Engineering Audit & Horizon Suggestions

Added [V2_0_0_AUDIT_AND_HORIZON_2026-11-18.md](history/V2_0_0_AUDIT_AND_HORIZON_2026-11-18.md)
(non-normative; pinned to `main` at `b7b1345ed162129133a7948ead7ed52e8fa5fc60`
on ARM64 macOS). Records:
- **Release-readiness blockers/gaps:** `t81_cli_stress_test_runner` version-string
  assertion (`cli_stress_test.cpp:225`), `check_architecture_targets.py` +
  `ARCHITECTURE.md` `_t81` target drift, `check_architecture_coherence.py` stale
  `core/vm/` paths, `cli/cli/core/main.cpp:242` license string mismatch
  (`MIT and GPL-3.0` vs `Apache-2.0`), `experiments/` `-Wc++17-extensions` warnings,
  `spec/axion-kernel.md` §1.1 AX-M5 note, and `release.yml` `SHA256SUMS`/repro-hash
  follow-ups.
- **Horizon proposals (Tier E):** `canonfs fsck --verify-hashes` (closing the
  observed readability-only `fsck` blind spot), portable SHA3-256 in
  `Axion::DeterminismDetector`, `T81VM::get_execution_mode()` (`FW-02`),
  `t81 ai inference run --checkpoint-canonfs`, and the zero-drift exact-rational
  lab example.

All existing holds (`RFC-00D7-F01` `M1–M6 STOP`, `SCG-08` Gate 2 `NO-GO`,
`H01`/10A `BLOCKED`, `AXION-AI-001` `HD01–HD06` open, canonical `H01–H08`)
remain unchanged.

---

## 2026-11-22 live queue refresh and RFC-00D1 materialization denial

```text
================================================================================
DATE / SESSION: 2026-11-22 / Refresh main and continue RFC-00D1 policy depth
REPOSITORIES AND PINNED COMMITS: t81-foundation main fast-forwarded c9bc4d75f..120b8dc90478fb25b82b11138fcc8101b3cffb37 (v2.2.0-12-g120b8dc90)
QUESTION OR HYPOTHESIS TESTED: Contributor roadmap queue versus live main, then whether directory export honors denial-before-host-materialization.
EVIDENCE EXAMINED: origin/main after fetch; gh pr list (35 open, 31 draft); CI runs 45084245015 and 45069281955; docs/ROADMAP.md; fs/canonfs_interchange_ops.cpp export_ref manifest branch.
WHAT WAS REPRODUCED: Local fast-forward. Then `cmake -S . -B build -G Ninja` and `cmake --build build --target canonfs_interchange_test -j8` on macOS ARM64; `./build/canonfs_interchange_test` exited 0. Full platform CI on 120b8dc90 was still in progress at inspection (sanitizers and macos-x86_64 gcc). Prior main CI failure was lychee GitHub 503, with the required quality gate failing as a consequence. Lint on 120b8dc90 had already passed.
WHAT WAS ONLY REPORTED OR MODELED: Open-PR check rollups and the in-progress CI job board. No Gate 2, H01, or F01 measurement.
RESULT / NEGATIVE RESULT: Roadmap row naming PRs #747, #748, and #750 was stale; all three are closed unmerged. Directory export created the destination before policy admission. The manifest path now creates that directory only when an admitted entry is about to be written. Holds unchanged.
KNOWN DEFECTS / CONFOUNDERS: Provenance records may still be written into CanonFS on a denied export. That is an evidence write, not host materialization of the export payload.
OPEN PRS AND CI STATUS: 35 open. Non-draft: #732 green docs, #666 informational armv9 failure, #664 benchmark plus quality-gate failure, #719 stale red CI. Draft #847 was failing determinism while other jobs ran. PRs #747/#748/#750 closed unmerged.
NEXT SINGLE ACTION: Keep RFC-00D1 target-side failure coverage narrow. Do not start SCG-08 Gate 2.
STOPPING CRITERION: Stop if a change adds a profile name, source/target kind, or interchange format, or if it treats a passing CI run as scientific acceptance.
================================================================================
DATE / SESSION: 2026-11-30 / Post-#921 Main Reconciliation, Sprints 1-3 Self-Hosting Loop & AI-Context / Architecture Refresh
REPOSITORIES AND PINNED COMMITS: t81-foundation origin/main@356a3678cfff42b75dc580986f4a168f9ed6249c; local branch cursor/self-hosting-ternary-ai@4aa0437300d411fe1e85c213f3ed21f32e9f8ede + working tree
QUESTION OR HYPOTHESIS TESTED: Reconcile origin/main (#914, #913, #920, #917, #921) and verify unmerged Sprints 1-3 (Tier6 SBDR1T2D inference, TiscGraphCompiler verify-and-repair, auto_quantize_gate, require-prog-sha3-512 + sbdr_path tx_commit, and bounded peephole+guard-fusion bootstrap_loop) while fixing conditional CanonFS attach regression and visualization monolith-split line drift.
EVIDENCE EXAMINED: git log 8c49c6b8..HEAD; tools/cli/core/{driver.cpp,cmd_vm_tisc_ir.cpp,mcp_server.cpp}; vm/{vm.cpp,vm_support.cpp,tensor_helpers.cpp,internal/vm_ai_opcodes.inc,jit/jit_compiler.cpp}; ffi/python/t81/{__init__.py,tisc_codegen.py}; tools/{pack_ternary_model.py,auto_quantize_gate.py}; examples/self-hosting-loop/bootstrap_loop.py; docs/ai-context/*; docs/architecture/*.
WHAT WAS REPRODUCED: Rebuilt t81 after fixing tools/cli/core/driver.cpp so run_tisc attaches CanonFS only when T81_CANONFS_ROOT is set or the program uses CanonFS/weights/Axion opcodes (resolving legacy unmarked .t81_canonfs migration failure in check_stdlib_surface_baseline.py); fixed 8 monolith-split line references in docs/architecture/visualization/ and verified validate_architecture_visualization.py --drift-check (0 anomalies); verified CURRENT_STATE.json schema and contract tests (tests/ci/test_current_state_contract.py, 14/14 ok, 1 skipped without jsonschema); verified Sprint 1-3 targeted CTest (12/12), E2E suites (6/6), freeze integrity (209 opcodes, 54 ordinals, empty git diff include/), and governance hygiene checks.
WHAT WAS ONLY REPORTED OR MODELED: Origin/main PR checks (#914-#921) observed via commit history and prior CI records; Horizon D Plane 2 neural OS helpers remain Planned / Design Target only (DEC-004).
RESULT / NEGATIVE RESULT: Verified end-to-end deterministic ternary inference (predicted_tokens=[56,49], 79.98% zero trits, 7872 skipped blocks), TiscGraphCompiler fault repair (10/10), quantize gate (perplexity_ratio=0.844746, token_agreement=1.0), and bounded self-hosting pass (261->201 instructions, pinned tx_commit, offline Ed25519 receipt verification) on synthetic fixtures. No hardware ternary speedup or production readiness claimed; non-canonical transformer fast paths kept strictly separate from canonical_fixed_authoritative().
KNOWN DEFECTS / CONFOUNDERS: Working branch cursor/self-hosting-ternary-ai is unmerged locally on macOS arm64; v2.3.1 tag remains unpushed so PyPI serves t81==2.3.0; pre-existing unmarked .t81_canonfs at repo root remains ignored except when explicitly requested.
OPEN PRS AND CI STATUS: Five active holds intact (F01 M1-M6 STOP, SCG-08 Gate 2 NO-GO, H01/10A BLOCKED, AXION-AI-001 HD01-HD06 via drafts #789-#791, T81-AIOPT-001 M2 EXECUTION_BLOCKED); frozen TISC v1.9.0 and PUBLIC_API_LOCK.json v2.3.1 unchanged.
NEXT SINGLE ACTION: Run clang-format-18 check, full local governance/architecture/fast CI verification, and open/review PR from cursor/self-hosting-ternary-ai if maintainer authorizes integration.
STOPPING CRITERION: Stop immediately if any edit alters frozen include/ headers, weakens Axion/CanonFS fail-closed enforcement, or promotes unmerged/synthetic branch proofs to normative or physical hardware claims.
================================================================================
DATE / SESSION: 2026-12-13 / AI-context full hygiene (overlays + hold wording + factual fixes)
REPOSITORIES AND PINNED COMMITS: t81-foundation fix/spin-substrate-next@239a4d77c00c6563a77629aa0788df22c6a86642; origin/main@b9dfa53e; tag v4.0.0@d9d27885
QUESTION OR HYPOTHESIS TESTED: Reevaluate docs/ai-context against live branch state; reconcile stale next-actions and hold wording without history rewrite.
EVIDENCE EXAMINED: docs/ai-context/*; docs/governance/{PUBLIC_API_LOCK,SUBSTRATE_CONTRACTS}.json; docs/BUILDABLE_NEXT_STEPS.md Held section; archive/records/audits/2026-11-29-hold-reevaluation/; tests/ci/test_current_state_contract.py
WHAT WAS REPRODUCED: CURRENT_STATE contract tests 14/14 (1 skipped without jsonschema); additive view 2026-12-13-ai-context-hygiene selected; AIOPT-001-M1 pin preserved in every operational view.
WHAT WAS ONLY REPORTED OR MODELED: No experiment rerun; no hold lift; no version bump; GHCR cli/docker defect left as known publish failure.
RESULT / NEGATIVE RESULT: Continuity package hygiene complete. Live hold ledger: F01 retired STOP; SCG-08 Option A closed / Option B unauthorized; H01/10A BLOCKED; AXION-AI-001 archived; AIOPT M2 retired; DEC-004 planned-only. Factual fixes: TISC 209 opcodes; RFC-00D8/00D9 Accepted; RFC-00D1 v1 Accepted; H07 identity aligned to #906. Oct/Nov H04/CMP3 next-actions demoted.
KNOWN DEFECTS / CONFOUNDERS: Older dated banners still contain historical Gate 2 NO-GO / HD01-HD06 open wording by design; top banners and selected_view govern live disposition.
OPEN PRS AND CI STATUS: Local docs-only working tree on fix/spin-substrate-next; no merge/release claimed.
NEXT SINGLE ACTION: Reviewer confirmation; then either continue post-v4.0.0 substrate spin or separately authorize a scientific protocol. Do not tag v5.0.0 from this hygiene.
STOPPING CRITERION: Stop if a change lifts a hold, edits include/ beyond docs, rewrites historical overlays, or claims PyPI/tag publication.
================================================================================
DATE / SESSION: 2026-12-29 / v4.0.0 maintenance, repository refresh, and status review
REPOSITORIES AND PINNED COMMITS: t81-foundation fix/substrate-ci-kit-continuity@c191072f9bf74bf74e47544d48bfaa56de4c97d3; origin/main@cc82b445a79205521954dd8f4c029f7ceedb53dc; tag v4.0.0@d9d27885
QUESTION OR HYPOTHESIS TESTED: Engineering maintenance. Is the repository's CI, documentation, and governance aligned with v4.0.0? No new scientific hypothesis was tested.
EVIDENCE EXAMINED: docs/architecture/; docs/status/; docs/governance/; .github/workflows/; scripts/ci/; docs/research/continuity/HYPOTHESIS_REGISTER_v1.json; research/experiments/ternary_substrate_kit/; GitHub PR and Actions state.
WHAT WAS REPRODUCED: Locally on macOS arm64: substrate kit (scalar 660, T81BigInt 2646, T81Int 840, packed 242, bigint_canonical_str 1816 passing), Dual-Rail, numeric format, MCP, and CLI contract tests, stranger_proof with a fresh _t81, governance checks, and the reworked AI Experiments CI stages. Hosted AI Experiments CI run 52545310021 passed.
WHAT WAS ONLY REPORTED OR MODELED: Historical H01-H08 dispositions were carried forward without rerunning experiments.
RESULT / NEGATIVE RESULT: Dependency firewall violations fixed without waivers; five surfaces classified Governed non-DCP; DOC-02 and RFC-00D1-H1 closed; H07 initiative row resynced. Frozen T81BigInt::str() still renders 691 of 1816 kit results as sign-magnitude.
KNOWN DEFECTS / CONFOUNDERS: CI-04 remains open to 2027-01-31; the signed multi-lane AI evidence pipeline is retired. A follow-up on this branch moved the legacy path scans to git grep, repaired the Python binding tests, and added the status anchor docs to the Windows sparse checkout.
OPEN PRS AND CI STATUS: Nine open PRs. #993 hosted CI in progress; the informational architecture job failed because rg is missing on the runner. #956, #983, #987, and #994 fail lint on the IBM 403. #990, #992, and #986 pass. #991 has one cancelled macOS job.
NEXT SINGLE ACTION: Review the completed hosted CI on PR #993 and decide whether to merge it.
STOPPING CRITERION: Stop if a change edits frozen include/t81 headers, lifts a hold, or treats branch-local results as merged or independently validated evidence.
================================================================================
DATE / SESSION: 2026-12-29 / PR #993 merge, CI runner pressure, and AI usage perception
REPOSITORIES AND PINNED COMMITS: t81-foundation origin/main@24742f65f0d1086cea037337e4a5e4b6f55cd72b; tag v4.0.0@d9d27885
QUESTION OR HYPOTHESIS TESTED: Engineering maintenance. No new scientific hypothesis was tested.
EVIDENCE EXAMINED: GitHub PR and Actions state; .github/workflows/; examples/research/agent-receipt-sidecar/ai_usability_eval.py; the native MCP tool list; README.md and agent quickstarts.
WHAT WAS REPRODUCED: Locally on macOS arm64: ai_usability_eval.py 26/26; Research Commons checks on Python 3.9.6; tests/python/test_installed_sdk.py against a CI-built wheel; the runner-miss rerun, discrete_process, and golden loop tests.
WHAT WAS ONLY REPORTED OR MODELED: Historical H01-H08 dispositions were carried forward without rerunning experiments. The AI usage review is a local inspection with no live model.
RESULT / NEGATIVE RESULT: PR #993 merged. #991, #992, #956, and #986 closed. fix/ci-runner-pressure carries the Dependabot updates, CI runner changes, packaging smoke tests, and a narrower replacement for #983.
KNOWN DEFECTS / CONFOUNDERS: CI-04 remains open to 2027-01-31. pip install t81 does not put t81 on PATH, and MCP input parameters have no descriptions.
OPEN PRS AND CI STATUS: #983, #987, #990, and #994 were open at this snapshot and are superseded by fix/ci-runner-pressure. Cross-platform determinism passed on main; T81 Foundation CI and CodeQL were still running.
NEXT SINGLE ACTION: Observe several clean nightly T81 Foundation CI runs on main, then close CI-04.
STOPPING CRITERION: Stop if a change edits frozen include/t81 headers, lifts a hold, or treats branch-local results as merged or independently validated evidence.
================================================================================
```
