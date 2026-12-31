# Changelog

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [Changelog](#changelog)
  - [[Unreleased]](#[unreleased])
  - [[4.1.0] - 2026-12-30](#[410]---2026-12-30)
    - [Added](#added)
    - [Fixed](#fixed)
  - [[4.0.0] - 2026-12-11](#[400]---2026-12-11)
    - [Added](#added)
    - [Changed](#changed)
  - [[3.3.0] - 2026-12-11](#[330]---2026-12-11)
    - [Added](#added)
  - [[3.2.0] - 2026-12-10](#[320]---2026-12-10)
    - [Added](#added)
    - [Fixed](#fixed)
  - [[3.1.0] - 2026-12-09](#[310]---2026-12-09)
    - [Added](#added)
    - [Changed](#changed)
    - [Fixed](#fixed)
    - [Security](#security)
  - [[3.0.0] - 2026-12-07](#[300]---2026-12-07)
    - [Added](#added)
    - [Changed](#changed)
    - [Fixed](#fixed)
  - [[2.3.1] - 2026-11-30](#[231]---2026-11-30)
    - [Added](#added)
    - [Changed](#changed)
    - [Fixed](#fixed)
  - [[2.3.0] - 2026-11-27](#[230]---2026-11-27)
    - [Added](#added)
    - [BREAKING CHANGES](#breaking-changes)
    - [Security](#security)
  - [[2.2.0] - 2026-11-22](#[220]---2026-11-22)
    - [Added](#added)
  - [[2.1.0] - 2026-11-19](#[210]---2026-11-19)
    - [Added](#added)
  - [[2.0.0] - 2026-11-17](#[200]---2026-11-17)
    - [Changed](#changed)
  - [[1.5.0] - 2026-03-14](#[150]---2026-03-14)
    - [Added](#added)
    - [Changed](#changed)
    - [Fixed](#fixed)
    - [Build/CI](#buildci)
  - [[1.3.2] - 2026-03-08](#[132]---2026-03-08)
    - [Added](#added)
    - [Fixed](#fixed)
    - [Changed](#changed)
    - [Added](#added)
    - [Fixed](#fixed)
    - [Changed](#changed)
    - [Build/CI](#buildci)
    - [Notes](#notes)

<!-- T81-TOC:END -->


> **Source of Truth:** This document defines the **history of changes** released to the public. For future plans, see [../ROADMAP.md](../ROADMAP.md).

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [4.1.0] - 2026-12-30

See full release notes in [`docs/releases/v4.1.0.md`](../releases/v4.1.0.md).

### Added

- **Governed, scriptable TernaryOS CLI (`#997`).** Added `t81 ternaryos` CLI and differential subset tests (`tests/python/test_ternaryos_cli.py`, `tests/cpp/ternaryos_subset_differential_test.cpp`). Guest tensor/float/fraction support and signed TernaryOS receipts remain deferred.
- **Local-only Hugging Face intake (`#999`, `#1003`).** Added `t81 model resolve-hf` to resolve local Hugging Face hub cache snapshots with zero network calls, wired into `examples/ai-and-inference/model-load-canonfs/run_real_hf_tiny_model.sh`.
- **Dual-Rail AVX-512 VPOPCNTDQ follow-through (`#1004` for `#555`).** Added `runtime/vm/dualrail_avx512.cpp` and `tests/cpp/dualrail_avx512_kernel_test.cpp` under governed non-DCP boundaries.

- **Opt-in llama.cpp GGUF dispatch.** Default builds keep `T81_ENABLE_LLAMA_CPP=OFF`. A `build-llama` configuration with the submodule present reports `llama.cpp.available: true` and dispatches governed `ai inference run` to the llama.cpp adapter. Without the adapter, that selection fails closed instead of emitting `synthetic_payload`. The adapter hashes and authorizes the model before loading llama.cpp. llama.cpp remains governed non-DCP under DEC-003.
- **Opt-in ONNX Runtime runner.** Default builds keep `T81_ENABLE_ONNX_RUNTIME=OFF`. An ONNX-enabled build locates a system ONNX Runtime, exposes `t81 internal onnx-run <model.onnx> --policy <policy.apl>`, hashes the model, and reports `onnx_runtime.available` only in that build. The first slice is a zero-input smoke test and is labeled governed non-DCP / statistical.
- **3D architecture dashboard.** `docs/architecture/visualization/` now describes v4.0.0 and is embedded in deck 81-03 of `index.html`. The November snapshot is kept under `history/2026-11-30/`.
- **`t81` console script.** The Python package installs a `t81` command, and `python -m t81` runs the bundled native CLI.
- **MCP tool metadata.** Every MCP input parameter has a description, every tool declares behavior annotations, and initialize returns `instructions`.
- **Hook exit codes.** `t81 hook eval --trit-exit-codes` exits `0` on Allow, `2` on Defer, and `1` on Deny.
- **External consumer golden loop.** `examples/external-consumer-template/agent_golden_loop.py` walks through preflight, an isolated commit, and receipt inspection.
- **Dual-Rail reference.** `t81.discrete_process` provides a pure-Python Dual-Rail integer accumulation reference for small fixtures.
- **Packaging smoke tests.** The Docker workflow runs the image before publishing, and each wheel runs the external consumer template.
- **Cyber Defense Analyst guide and workbench.** A CISA Work Role 511 guide, an analyst workbench example, and an LCARS role card.

### Fixed

- **Receipt verification.** `t81 receipt verify-handoff` and `verify-envelope` recompute SHA3-512 digests and verify Ed25519/PQC signatures. Claimed JSON `"verified"` flags are ignored. Both commands require public keys; envelope verification also requires `--payload`.
- **CanonFS GC and fsck.** Snapshot `MANIFEST.txt` object paths are GC roots, and `fsck` fails when the store is missing.
- **CLI contracts.** `trace canonicalize|export -o` writes the output file, `policy test` accepts `allowed-ternary-model-hashes` and keeps the human `Status: VALID` report, `env doctor`/`env paths` honor `T81_CANONFS_ROOT`, and `ai quantize --input` reads the documented file flag.
- **Artifact writes.** `t81 artifact write-record` validates CanonHash81 refs before writing, matching `write-store-record` and `validate-record`.
- **AI scaffolds.** `ai benchmark run` no longer emits canned latency or throughput, `ai policy test` exits 1 on deny, and `workflow replay`/`report` inspect the artifact instead of always printing pass. `ai quantization inspect`, `ai workflow run`, and `ai observability trace` now label scaffold behavior. Backend selection reports `backend_available: false` when llama.cpp is not in the build. `ai backend capabilities` reports whether llama.cpp and ONNX are available in the current build.
- **Python consumer path.** Source-tree docs state the native `_t81` requirement, and `McpClient` can forward `--ternaryos-policy`.
- **Examples and help.** The CanonFS policy proof and supply-chain quarantine demo match current WeightsLoad and dual-rail checks. `ai run`, `ai verify --model`, and `ai benchmark` are labeled synthetic stubs. Help, completions, the man page, and `project init` name `receipt`, `hook`, and `artifact`. Example runners compile `runtime/crypto/sha3.cpp` and `runtime/isa/encoding.cpp`.
- **Agent onboarding.** `t81 mcp init` prints the absolute path of the running binary, the documented `McpClient` examples create their sample files, and `ai_usability_eval.py` exercises all 17 MCP tools.
- **Explicit deny guidance.** `minimal_delta` for an explicit `deny-path` rule points to another path or the policy owner. Unknown MCP tools return `ERR_UNKNOWN_TOOL`.
- **AI-context entry point.** `START_HERE.md` opens with one live status block and a task-based loading order. Older overlays moved to `docs/ai-context/history/`.
- **CI runner pressure.** Superseded pull request runs are cancelled, the runner-miss rerun covers Research Commons and Python Wheels, and Research Commons uses one job per OS.
- **GitHub Actions updates (`#987`, `#990`, `#994`).** `codeql-action` 4.39.7, `create-pull-request` 8.1.5, and `action-gh-release` 3.1.1.
- **Docker demo paths.** The container demo now runs from the image's script directory and uses the current example paths, and a path check guards both. The builder stage installs `ca-certificates` for the TLS-verified FTXUI download.
- **Legacy path scans and Python binding tests.** The legacy path scans use `git grep`, and the Python binding tests run against the installed `t81` package in the Python Wheels workflow.
- **Dependency firewall.** The seven recorded violations are resolved in code: the orphaned CSI files moved to `archive/legacy/legacy_orphans/vm/`, and the CLI reads Dual-Rail telemetry through `runtime/src/vm/dualrail_telemetry.hpp`.
- **Governance surface register.** The MCP control plane, Ed25519 receipts, provider governance, Python SDK, and CLI are classified as Governed non-DCP.
- **AI Experiments CI.** The workflow now runs the AI checks that exist on this tree. Stale status docs fail only for AI sandbox changes.
- **Canonical BigInt rendering.** `runtime/src/core/canonical_bigint_str.hpp` renders negative values as canonical balanced ternary without changing the frozen `T81BigInt::str()`.
- **Research and SDK alignment.** The H07 disposition in `docs/research/HUMAN_AI_RESEARCH_INITIATIVE.md` matches the hypothesis register, and source-tree `stranger_proof` explains its native extension requirement.
- **Repository checks and documentation refresh.** CI checks, build paths, and repository configuration now use the current layout, and architecture, contributor, governance, and user docs are aligned with `v4.0.0`.
- **CLI and model intake (`#985`).** `t81 mcp init` matches the agent airlock kit, model-import reports can be sealed into CanonFS, and the external consumer template checks `t81 hook eval`.
- **VM bounds (`#953`).** `TNew` is bounded so the VM fuzzer cannot exhaust memory.
- **CI and packaging (`#976`, `#981`, `#988`).** Restored Ubuntu sources and macOS Intel ccache, fixed the Dockerfile `cli/docker/` path, and pointed Axion trace capture at `cli/axion_policy_validator.py`.

## [4.0.0] - 2026-12-11

See full release notes in [`docs/releases/v4.0.0.md`](../releases/v4.0.0.md).

### Added

- **Native evidence packet verification (`#979`).** `t81 receipt verify-packet` verifies an evidence packet offline and emits `t81.eval-packet-verify.v1`.
- **Substrate and ecosystem boundary (`#979`).** [`SUBSTRATE_ECOSYSTEM_BOUNDARY.md`](../architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md) separates the substrate in this repository from ecosystem projects in separate repositories.

### Changed

- **Version alignment.** `pyproject.toml`, `PUBLIC_API_LOCK.json`, and `SUBSTRATE_CONTRACTS.json` move to `4.0.0`. The `include/t81/**/*.hpp` layout is unchanged apart from the `config.hpp` version constants. The external consumer template now pins `t81>=4.0.0,<5.0.0`.

## [3.3.0] - 2026-12-11

See full release notes in [`docs/releases/v3.3.0.md`](../releases/v3.3.0.md).

### Added

- **Substrate contract manifest (`#977`).** `docs/governance/SUBSTRATE_CONTRACTS.json` and `t81_substrate_contracts_test` lock version alignment, public CLI JSON schemas, and ternary exit codes.
- **Top-level crypto agility exports.** `crypto_agility`, `CryptoEpochPolicy`, `OpenSslPqcBackend`, `SignatureEntry`, and `SignatureEnvelope` are exported from `t81`.
- **Ecosystem starters.** `examples/external-consumer-template/` and an updated `examples/agent-airlock-kit/`.
- **Reference evaluation packet.** A synthetic `DEC-004` baseline packet in `examples/research/dec004-second-frontier-eval/sample_packet/`.

## [3.2.0] - 2026-12-10

See full release notes in [`docs/releases/v3.2.0.md`](../releases/v3.2.0.md).

### Added

- **Crypto-epoch policy (`#973`).** `axion_root.apl` accepts `crypto-epoch:<mode>`, `t81 receipt verify-handoff` enforces it through `--policy`, and `t81 receipt verify-envelope` verifies signature envelopes natively.
- **`DEC-004` evaluation harness (`#971`, `#974`).** A preregistered three-arm harness in `examples/research/dec004-second-frontier-eval/` with content-addressed evidence packets.

### Fixed

- **GCC Ed25519 verification (`#972`).** Field arithmetic now uses radix $2^{51}$.

## [3.1.0] - 2026-12-09

See full release notes in [`docs/releases/v3.1.0.md`](../releases/v3.1.0.md).

### Added

- **Accepted RFC-00D8 and RFC-00D9 (`#961`).** Compact MCP envelopes and receipt-backed capability elevation became accepted specs.
- **Capability elevation commands (`#966`).** `t81 receipt grant-elevation`, `revoke-elevation`, and `verify-elevation`, with enforcement in `t81.policy_preflight` and `t81.tx_commit`.
- **Substrate self-test and airlock kit (`#966`).** `t81 env doctor --smoke` and `examples/agent-airlock-kit/`.
- **Research seeds (`#961`).** A bounded `DEC-004` D1 advisory prototype and the `t81.base81_resolver` RFC-00D0 seed.
- **PQC backend and federated handoffs (`#970`).** `OpenSslPqcBackend`, `t81.federated_handoff`, and `t81 receipt verify-handoff`. RFC-00D4-PQC remains a draft.

### Changed

- **MCP server modules (`#961`).** `cli/cli/core/mcp_server.cpp` is split into modules under `cli/cli/core/mcp_internal/`.

### Fixed

- **`t81 vm run` CanonFS attachment.** `.t81_canonfs` is attached only when a root is configured or the program needs it.
- **JIT overflow (`#970`).** Integer arithmetic in `runtime/vm/jit/jit_compiler.cpp` guards against signed overflow.

### Security

- **Command capability bypass.** `allow-cmd:` evaluation rejects shell substitution and newlines and evaluates chained subcommands independently.

## [3.0.0] - 2026-12-07

See full release notes in [`docs/releases/v3.0.0.md`](../releases/v3.0.0.md).

### Added

- **17-tool native MCP server (`#949`, `#950`).** `t81.policy_preflight`, `t81.receipt_inspect`, `decision_reason` and `minimal_delta`, `agent_advisory`, `expected_read_hashes`, and compact framing.
- **Hook and receipt diff.** `t81 hook eval` and `t81 receipt diff`.
- **Python SDK modules.** `t81.McpClient`, `t81.AdvisoryProposer`, `t81.eval_compare`, and draft `t81.crypto_agility`.
- **Accepted RFC-00D1 (`#948`).** The v1 JSON interchange contract for CanonFS.

### Changed

- **Repository layout (`#951`).** Thirty top-level directories were consolidated into twelve. `include/t81/**/*.hpp` stayed in place. Migration: [MIGRATION_v2_to_v3.md](../how-to/MIGRATION_v2_to_v3.md).
- **CI coverage.** libFuzzer with ASan/UBSan, TSan, Windows 13-test parity, and native ARM64 wheels.

### Fixed

- **Deterministic seeds (`#946`).** `runtime/fs/` and `runtime/codec/` no longer use unseeded randomness.

## [2.3.1] - 2026-11-30

See full release notes in [`docs/releases/v2.3.1.md`](../releases/v2.3.1.md).

### Added

- **Receipt & Airlock Inspector.** `t81 receipt inspect` verifies CanonFS ledgers and exported bundles offline, and extracts quarantined blobs safely with `--dump-out`. The Python entry point `t81-inspect` (`t81.inspector`) renders the same data as an offline HTML report.
- **Path-scoped MCP capability rules.** `.apl` policies accept `allow-path:`, `defer-path:`, and `deny-path:` glob rules, with deny taking precedence over defer and allow.
- **Multi-file atomic transactions.** `t81.tx_begin` accepts `target_paths` for all-or-nothing commit and rollback groups. The single-file `target_path` form still works.
- **Signed `-1`, `0`, and `+1` receipts.** `t81.tx_commit` seals an Ed25519 RFC-00D4 receipt for every verdict.

### Changed

- **`trit = 0` quarantine.** A deferred commit (`trit = 0`) stores its entries in CanonFS under `quarantine_canonfs_ref` and does not publish them. Previously a deferred advisory collapsed to `-1`.

### Fixed

- **Python wheel contents for the 60-second proof (`#905`).** `t81==2.3.0` on PyPI was built before `t81.examples.stranger_proof` and the bundled `t81` CLI. `2.3.1` packages both, so `python -m t81.examples.stranger_proof` runs from the installed wheel. The public C++ headers change only in the version macros.

## [2.3.0] - 2026-11-27

See full release notes in [`docs/releases/v2.3.0.md`](../releases/v2.3.0.md).

### Added

- **Native C++23 Ed25519 Receipts & Wycheproof Hardening (`src/crypto/ed25519_bundle.cpp`):** RFC 8032 signing/verification + `verify_dag`, Wycheproof canonical `y < p` and 8 small-order torsion point rejections, cross-compiler GCC/Clang/MSVC support, and atomic offline forensic bundle export (`t81 receipt export`).
- **DPE + MCP Transactional Unification & Three-Plane Contract (`#888`, `#897`, `#901`):** `DpeMcpCoordinator` (`tx_begin`/`tx_commit`/`tx_abort`), KEV/advisory fail-closed MCP gating (`ERR_KEV_ADVISORY_BLOCKED`, `DEFER_ADVISORY_REVIEW`, `ERR_MANIFEST_DIGEST_MISMATCH`), Three-Plane `ERR_PLANE_BYPASS_DENIED` + `plane_transition` evidence schema, TLA+ `DpeBatchCommit` & `PlaneTransitionInvariant`, and cross-platform differential oracles (`cross_platform_differential_test.py`, `t81_three_plane_differential_test`).
- **M3 Python SDK, BitNet-2B Streaming & Enclave Runner (`#887`, `#888`, `#898`):** `PyProviderGovernor` governed Python SDK bindings, `AcceleratorBackend` abstraction, `--chunk-bytes` 2B BitNet streaming (`4.0×` vs INT8 storage) with Apple M2 `R3` Metal dispatch receipt, and experimental `t81 enclave run`.
- **Stratified AI OS Blueprint & Governance Hygiene (`#896`, `#899`, `#900`, `#851`, `#853`, `#854`, `#859`, `#902`):** `docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md` (`DEC-004`, Horizon D — *Planned / Design Target*), architecture & root docs reconciliation (19 broken links repaired), RFC index & ADR collision checker (`114` RFCs, `7` ADRs), CI `set -o pipefail` exit-code propagation, `SCG-08` Gate 1 reproduction audit record & warning cleanup, and 16 archived historical research reports under `docs/research/archive/`.

### BREAKING CHANGES

- **MCP filesystem confinement.** `t81 mcp serve` file tools resolve `..` and symlinks and refuse paths outside `--root` (the working directory when `--root` is omitted), including absolute paths and symlinks that leave the root. Percent-encoded dots and slashes stay literal name characters. An embedded NUL is rejected. Reads stop at 64 MiB. Migration: [mcp-serve-weightsload-fail-closed.md](../how-to/migration/mcp-serve-weightsload-fail-closed.md).
- **MCP policy required.** `t81.run_subgraph` and `t81.tx_commit` require `policy_path`. A commit without a policy leaves the backup in place.
- **Governed `WeightsLoad` fails closed.** With a `PolicyEngine` attached, `WeightsLoad` is a `SecurityFault` unless the tensor name is an exact entry of `allowed-tensor-hashes` or `allowed-ternary-model-hashes`. An empty allowlist, an empty name, or a model checksum that is not the tensor name does not admit the load. A VM with no policy still uses `AllowAllEngine`, and that ungoverned path is unchanged. Later model-backed ops still check `allowed-ternary-model-hashes` against the model checksum.

### Security

- Confined `t81 mcp serve` file reads and writes to the configured roots and closed the empty-name `WeightsLoad` allow when some other allowlist entry was present.

## [2.2.0] - 2026-11-22

See full release notes in [`docs/releases/v2.2.0.md`](../releases/v2.2.0.md).

### Added
- **Python SDK (`t81==2.2.0`, 31 PyPI files including CPython `3.14` wheels):** `CanonRef` digest reconstruction and `CanonRef.to_cli_handle()`, `StepLimitExceeded` pause/resume with `vm.halted` and `compile_and_run(..., max_steps=...)`, read-only `vm.axion_events` snapshots, dynamic tensor element-count validation, fixed-size tensor negative indexing, and `int()` conversion for `T81Int`/`BigInt`.
- **Post-`v2.2.0` `main` Integrations (`v2.2.0` → `8aa086906`):** TernaryOS v0.2 MCP multi-agent transactional isolation + `ai_usability_eval.py` (`23/23` adversarial trials, PRs `#861`/`#872`), TLA+ `TernaryOSTransactions` TLC CI (`14,227,489` states / `0` errors, PR `#862`), native `x86_64` AVX2 L3 & off-L3 DRAM sweeps (PRs `#863`/`#864`), `M1` `ProviderGovernor` (`t81.provider.evidence.v1`, `AT-01..AT-10`, PR `#865`), and `H06-MEM-04` Phase 3 sparse-aware Apple Metal/CPU regime dispatch (`PRs #873/#880/#882`).

## [2.1.0] - 2026-11-19

See full release notes in [`docs/releases/v2.1.0.md`](../releases/v2.1.0.md).

### Added
- **Hardened 15-Tool Native C++ MCP Server (`t81 mcp serve`):** `ScopedJsonParser`, `t81.verify_subgraph`, `t81.diff_check`, `t81.memory_search`, `t81.adapter_apply`, and fail-closed halting `t81.run_subgraph`.
- **`T81VM` Dual-Rail `(P, N)` `TMatMul` & `CanonFS` `SBDR1T2D` Caching:** NEON + AVX2 Dual-Rail popcount with block-zero activation skipping and lazy `CanonDualRailRhsCache` (`t81_dualrail_sbdr_vm_test`).
- **BitNet Safetensors Ingester:** `BF16` decoding, `absmean_gamma`, `--emit-sbdr`, and `--emit-sbdr2d` verified on `models/tiny-random-llama-exported.safetensors`.
- **Governance & CLI Parity:** Grouped `t81 --help` (`24` topics) and `18/18` CI governance scripts unmasked under `set -euo pipefail`.

## [2.0.0] - 2026-11-17

See full release notes in [`docs/releases/v2.0.0.md`](../releases/v2.0.0.md).

### Changed
- **Major Version & Public API Lock Baseline:** Aligned `CMakeLists.txt`, `pyproject.toml`, `include/t81/config.hpp`, and `PUBLIC_API_LOCK.json` to `2.0.0`; switched persistent `CanonFS` stores to `h1-` lowercase-hex (`t81-canonfs-hex-v1`); defaulted `AxionVerdict` to fail-closed `Deny`.
- **Native C++ MCP Server & Accountable Decision Bundles:** Initial `t81 mcp serve` (`~109 µs` warm `gate_check`), `t81 ai checkpoint-verify`, and draft `RFC-00D4` receipt sidecar (`11/11` gauntlet scenarios).

## [1.5.0] - 2026-03-14

### Added
- **Axion Governance Kernel Runtime**: Complete kernel runtime layer with service contracts, device arbitration, and fault management
- **RFC-00B4**: Axion userland service contract specification defining ABI, service boundaries, and lifecycle management
- **QEMU ARMv8 EFI Support**: Full ARMv8 EFI boot support with startup reports and artifact generation
- **Enhanced Axion Shell**: Object-native reads, durable inspection commands, session management, and typed input
- **Radix Page Table**: Implementation of Axion MMU with radix table diagnostics and permission faults
- **Executive Storage**: CanonFS-backed executable storage with auto-attachment and external repository binding
- **VirtualBox Support**: x86_64 VirtualBox HAL scaffolding with VMSVGA and E1000 guest bindings
- **Service Lifecycle**: Complete service suspend/resume lifecycle with health transitions and recovery reports
- **IPC Messaging**: Message-passing IPC with kernel runtime scheduler and device arbitration
- **Diagnostics**: Comprehensive kernel service diagnostics, fault reporting, and recovery status tracking

### Changed
- **Axion Naming**: Officially adopted "Axion" as the working name for the ternary-native OS
- **RFC Organization**: Moved Axion RFCs into the spec tree with normalized metadata
- **Experimental Layout**: Reorganized Axion experimental directory structure for better navigation
- **Documentation**: Updated root README to expose Axion v0.1.0-alpha status and architecture

### Fixed
- **Pager Work**: Coalesced duplicate pager work and added comprehensive backlog tracking
- **Memory Management**: Fixed allocation pathologies in T81BigInt division operations
- **Shell Stability**: Stabilized kernel service runtime and tightened request semantics

### Build/CI
- **Phase 4 Proofs**: Strengthened QEMU display, network, persistence, and recovery proofs
- **Testing**: Added comprehensive Axion kernel, shell, and MMU test coverage

## [1.3.2] - 2026-03-08

### Added
- `code profile` compile-and-profile workflow for `.t81` and `.tisc` inputs.
- `tisc stats`, `trace filter`, `determinism multi-run`, `ir validate`, `axion audit`, `env clean`, `weights export`, and the `tier` command family.
- `--dry-run` support for `canonfs rollback` and `canonfs gc`.

### Fixed
- `project build`, `project run`, and `project test` now dispatch correctly instead of falling through to `Unknown command: code`.
- `memory-stats` is accepted consistently by argument parsing and now emits the expected legacy alias warning.
- Help routing for `env check`, `env diag`, `env feedback`, and `project build/run/test` now resolves to the correct subcommand help.
- CLI help output now goes to `stdout`, restoring normal pipe and redirection behavior.
- Global parse errors no longer call `std::exit(1)` directly.
- `--json` failures now emit a JSON error envelope with schema `t81.error.v1`.

### Changed
- Help dispatch is deduplicated across `help` and `--help` entry paths.
- `lang` help now explicitly documents that it is a compatibility alias for `code` plus `ir`.
- CLI reference manual and contract tests were updated to match the shipped command surface and help/output behavior.

### Added
- Support for assignment to array indices (e.g., `arr[i] = x`) and object fields (e.g., `obj.field = x`).
- `T81Int::significant_trits()` method to determine the number of used trits.
- `std::span` optimization in `T81BigInt` Karatsuba multiplication, avoiding unnecessary vector copies.
- Fast path in `T81BigInt` multiplication and addition to avoid `Axion trap` logs for expected overflows.
- Implemented `gumbel_add` in `T81Prob` using `T81Entropy` for deterministic Gumbel noise injection.
- Regression tests for `T81BigInt` division allocation pathology (`t81_bigint_allocation_pathology_test`, `t81_bigint_allocation_guardrail_test`).
- Implemented `extended_gcd` and `modular_inverse` for `T81BigInt`, enabling basic cryptographic primitives.

### Fixed
- Allocation pathology in `T81BigInt::div_mod` (and `to_std_chunks`) by reserving vector capacity, preventing quadratic growth during division of large numbers.

### Changed
- Documentation baseline aligned to C++23-default reality across root/docs guides and status reports.
- Root `.tisc` artifacts moved into `examples/tisc/` to keep repository root clean.
- Repository audit snapshots refreshed (`archive/records/inventories/repo_tree*.txt`, `archive/records/inventories/repo_inventory.tsv`).
- Added RFC draft `RFC-0024` to track spec/governance wording alignment for C++23 default + C++20 compatibility lane.

### Build/CI
- Single-threaded local ritual support is documented and validated for host-stability workflows.

### Notes
- Historical completed work is retained in commit history and supporting docs (`../explanation/ANALYSIS.md`, `system-status.md`).
