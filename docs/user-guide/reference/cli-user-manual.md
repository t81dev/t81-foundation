# T81 CLI User Manual

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 CLI User Manual](#t81-cli-user-manual)
  - [1. Quick Start](#1-quick-start)
  - [1.1 Reviewer Notes](#11-reviewer-notes)
  - [2. Global Options](#2-global-options)
  - [3. Command Tiers](#3-command-tiers)
  - [4. Commands](#4-commands)
    - [4.1 Domain-First Groups](#41-domain-first-groups)
    - [4.2 `project`](#42-`project`)
    - [4.10a `memory-stats`](#410a-`memory-stats`)
    - [4.11 `test`](#411-`test`)
    - [4.12 `doctor`](#412-`doctor`)
    - [4.12a `env check` / `env paths` / `env diag` / `env toolchain`](#412a-`env-check`--`env-paths`--`env-diag`--`env-toolchain`)
    - [4.13 `fmt`](#413-`fmt`)
    - [4.14 `pkg` (labs)](#414-`pkg`-labs)
    - [4.15 `benchmark`](#415-`benchmark`)
    - [4.16 `weights`](#416-`weights`)
    - [4.17 `model`](#417-`model`)
    - [4.18 `policy`](#418-`policy`)
    - [4.17a `axion`](#417a-`axion`)
    - [4.18 `trace`](#418-`trace`)
    - [4.18a `canonfs`](#418a-`canonfs`)
    - [4.18b `determinism`](#418b-`determinism`)
    - [4.18c `vm`](#418c-`vm`)
    - [4.18d `tisc`](#418d-`tisc`)
    - [4.18e `ir`](#418e-`ir`)
    - [4.18f `tier`](#418f-`tier`)
    - [4.19 `llama-run` (experimental)](#419-`llama-run`-experimental)
    - [4.20 `onnx-run` (experimental)](#420-`onnx-run`-experimental)
    - [4.21 `completion`](#421-`completion`)
    - [4.21 `artifact`](#421-`artifact`)
    - [4.22 `c`](#422-`c`)
    - [4.23 `llvm`](#423-`llvm`)
    - [4.24 `mlir`](#424-`mlir`)
    - [4.25 `man`](#425-`man`)
    - [4.26 `feedback`](#426-`feedback`)
    - [4.27 `mcp`](#427-`mcp`)
    - [4.28 `enclave`](#428-`enclave`)
    - [4.29 `hook`](#429-`hook`)
    - [4.30 `receipt`](#430-`receipt`)
    - [4.31 `ternaryos`](#431-`ternaryos`)
  - [5. Help Contract](#5-help-contract)
  - [6. Exit and Output Behavior](#6-exit-and-output-behavior)
  - [7. Known Command Validation Rules](#7-known-command-validation-rules)
  - [8. Notes on Documentation Scope](#8-notes-on-documentation-scope)
    - [4.32 `rust`](#432-`rust`)
    - [4.33 `python`](#433-`python`)

<!-- T81-TOC:END -->


This is the operator manual for the `t81` CLI.
Everything in this document is intended to match the current shipped binary behavior.

**Last Updated:** December 30, 2026

## 1. Quick Start

Build:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
```

Show top-level help:

```bash
./build/t81 --help # docs-smoke
```

Minimal compile/run flow:

```bash
./build/t81 code check examples/core-language/hello_world.t81
./build/t81 code build examples/core-language/hello_world.t81 -o hello.tisc
./build/t81 code run hello.tisc
```

## 1.1 Reviewer Notes

This manual is the support contract for the shipped `t81` binary. If a command,
flag, or output shape is not documented here or in
[`docs/process/product/CLI_JSON_SCHEMA_CONTRACTS.md`](../../process/product/CLI_JSON_SCHEMA_CONTRACTS.md),
it is not part of the stable public automation contract.

Support boundary:

- Primary operator surface: `code` (preferred over `lang` aliases), `project`,
  `env`, `mcp`, `hook`, `receipt`, `canonfs`, `determinism`, `vm`, `tisc`,
  `ir`, `weights`, `model`, `policy`, `axion`, and `trace`.
- Experimental TUI: prefer `t81 ui` (aliases `studio` / `agent`). Not a
  beginner or CI product-smoked primary surface; requires `-DT81_BUILD_TUI=ON`.
- Opt-in frontends (`c` / `rust` / `python` / `llvm` / `mlir`) are **OFF** in
  default builds; they need matching `-DT81_ENABLE_*=ON` cmake flags.
- `internal ...` commands are operations-focused or experimental and should
  not be treated as beginner or long-term product UX.
- `llama-run` is explicitly experimental and non-DCP (`-DT81_ENABLE_LLAMA_CPP=ON`).
  Default builds keep that flag OFF. See the opt-in llama.cpp section in
  [`INSTALL.md`](../quickstart/INSTALL.md).
- `onnx-run` is governed non-DCP / statistical (`-DT81_ENABLE_ONNX_RUNTIME=ON`).

Determinism scope:

- Determinism claims apply only to the surfaces called out in the determinism
  registry and related governance docs, not to the entire CLI.
- Commands that inspect the host environment, install files, or depend on local
  workstation state such as `env`, `completion`, `man`, `feedback`, and most
  `internal` flows are operational tooling, not deterministic proof surfaces.
- Reviewer entry points for determinism scope and residual risk are
  [`docs/governance/DETERMINISM_THREAT_MODEL.md`](../../governance/DETERMINISM_THREAT_MODEL.md),
  [`docs/reference/CAPABILITY_CONTRACT.md`](../../reference/CAPABILITY_CONTRACT.md),
  and [`docs/reference/REPRODUCIBILITY.md`](../../reference/REPRODUCIBILITY.md).

Machine-readable contract:

- `--json` output is versioned by schema ID.
- When a command fails before producing a domain-specific JSON payload, the CLI
  emits `t81.error.v1` on `stdout`.
- Exit code expectations are listed in section 6 and should be treated as part
  of the automation contract.

## 2. Global Options

These options are accepted before or after the command token:

- `-h`, `--help`
- `-V`, `--version`
- `-q`, `--quiet`
- `-v`, `--verbose`

Examples:

```bash
./build/t81 -q version # docs-smoke
./build/t81 version -q # docs-smoke
./build/t81 help code # docs-smoke
./build/t81 help project # docs-smoke
./build/t81 help env # docs-smoke
./build/t81 help internal # docs-smoke
./build/t81 help completion # docs-smoke
./build/t81 help man # docs-smoke
./build/t81 help feedback # docs-smoke
./build/t81 code test --json --list # docs-smoke
./build/t81 env doctor --json # docs-smoke
./build/t81 completion bash # docs-smoke
./build/t81 man # docs-smoke
./build/t81 help advanced # docs-smoke
./build/t81 help labs # docs-smoke
```

## 3. Command Tiers

`t81 --help` shows the core workflow commands.
Domain-first command families:

- `t81 code <action> [args]`
- `t81 project <action> [args]`
- `t81 env <action> [args]`
- `t81 internal <action> [args]`
- `t81 canonfs <action> [args]`
- `t81 determinism <action> [args]`
- `t81 vm <action> [args]`
- `t81 tisc <action> [args]`
- `t81 ir <action> [args]`
- `t81 c <action> [args]`
- `t81 llvm <action> [args]`
- `t81 mlir <action> [args]`
- `t81 tier <action> [args]`
- `t81 weights <action> [args]`
- `t81 policy <action> [args]`
- `t81 axion <action> [args]`
- `t81 trace <action> [args]`

Additional curated help topics are available via:

- `t81 help advanced`
- `t81 help labs`

Current Labs commands include `pkg`, `benchmark`, `repro-hash`,
`canonize-tensor`, `canonize-file`, `memory-stats`, `llama-run`, and `onnx-run`.
`code` is the preferred general workflow surface. `lang` exposes the same
frontend workflow plus direct IR-oriented helpers, and `tensor` is a narrow
artifact utility family for canonicalization and inspection.

## 4. Commands

### 4.1 Domain-First Groups

```text
t81 code <action> [args]
t81 project <action> [args]
t81 env <action> [args]
t81 internal <action> [args]
t81 canonfs <action> [args]
t81 determinism <action> [args]
t81 vm <action> [args]
t81 tisc <action> [args]
t81 ir <action> [args]
t81 c <action> [args]
t81 llvm <action> [args]
t81 mlir <action> [args]
t81 tier <action> [args]
t81 weights <action> [args]
t81 policy <action> [args]
t81 axion <action> [args]
t81 trace <action> [args]
t81 ai <action> [args]
t81 artifact <action> [args]
t81 completion <bash|zsh|fish>
t81 man [--install-dir <dir>]
t81 feedback <submit|report> [options]
```

Primary workflow actions:

```text
t81 lang check <file.t81>
t81 lang build <file.t81|file.t81w> [-o <file.tisc>] [--weights-model <model.t81w>]
t81 lang validate <file.t81> [--json]
t81 lang export <file.t81> [--json] [-o <file>]
t81 code check <file.t81>
t81 code fmt [options] <file...>
t81 code build <file.t81|file.t81w> [-o <file.tisc>] [--weights-model <model.t81w>]
t81 code run <file.t81|file.tisc> [--policy <policy.apl>] [--trace] [-o <file>|--output <file>] [--weights-model <model.t81w>]
t81 code profile <file.t81|file.tisc> [--policy <policy.apl>] [--json]
t81 code test [options] [-- <ctest args...>]
t81 code disasm <file.tisc>
t81 code debug <file.t81|file.tisc> [--policy <policy.apl>] [--weights-model <model.t81w>]
t81 code repl [--weights-model <model.t81w>] [--policy <policy.apl>]
t81 repl [--weights-model <model.t81w>] [--policy <policy.apl>]
t81 canonfs put-file <file> [--canonfs-root <path>]
t81 canonfs put-tensor <file> [--canonfs-root <path>]
t81 canonfs ls [--json] [--canonfs-root <path>]
t81 canonfs get <sha3-256:hash> [-o <file>] [--json] [--canonfs-root <path>]
t81 canonfs stat <sha3-256:hash> [--json] [--canonfs-root <path>]
t81 canonfs verify <sha3-256:hash> [--json] [--canonfs-root <path>]
t81 canonfs snapshot [--json] [--canonfs-root <path>]
t81 canonfs snapshot-diff <lhs> <rhs> [--json] [--canonfs-root <path>]
t81 canonfs rollback --to <hash> [--dry-run] [--json] [--canonfs-root <path>]
t81 canonfs gc [--dry-run] [--json] [--canonfs-root <path>]
t81 canonfs repair [--dry-run] [--json] [--canonfs-root <path>]
t81 determinism verify [dir]
t81 determinism verify-run <file.tisc> [--policy <policy.apl>] [--json]
t81 determinism compare-run <file.tisc> [--policy <policy.apl>] [--json]
t81 determinism certify <file.tisc> [--policy <policy.apl>] [--json]
t81 determinism explain <file.tisc> [--policy <policy.apl>] [--json]
t81 determinism hash <file> [--json]
t81 determinism trace-hash <trace.txt> [--json]
t81 determinism diff <lhs> <rhs> [--json]
t81 determinism diff-trace <lhs> <rhs> [--json]
t81 determinism multi-run <file.tisc> --count <n> [--policy <policy.apl>] [--json]
t81 determinism baseline <dir> [--source-dir <src>] [--json]
t81 determinism bisect <dir> [--json]
t81 vm run <file.tisc> [--policy <policy.apl>] [-o <trace.txt>]
t81 vm debug <file.tisc> [--policy <policy.apl>]
t81 vm trace <file.tisc> [--policy <policy.apl>] [-o <trace.txt>]
t81 vm until <file.tisc> --pc <n> [--policy <policy.apl>] [--steps <n>] [--json]
t81 vm step <file.tisc> [--policy <policy.apl>] [--count <n>] [--json]
t81 vm regs <file.tisc> [--policy <policy.apl>] [--steps <n>] [--json]
t81 vm stack <file.tisc> [--policy <policy.apl>] [--steps <n>] [--limit <n>] [--json]
t81 vm mem <file.tisc> --addr <n> [--policy <policy.apl>] [--steps <n>] [--json]
t81 vm state <file.tisc> [--policy <policy.apl>] [--json]
t81 vm profile <file.tisc> [--policy <policy.apl>] [--json]
t81 vm explain-trap <file.tisc> [--policy <policy.apl>] [--json]
t81 tisc disasm <file.tisc>
t81 tisc validate <file.tisc> [--json]
t81 tisc stats <file.tisc> [--json]
t81 tisc encode <file.base81> [-o <out.tisc>] [--json]
t81 tisc decode <file.tisc> [-o <out.base81>] [--json]
t81 tisc diff <a.tisc> <b.tisc> [--json]
t81 ir show <file.t81>
t81 ir dump <file.t81>
t81 ir validate <file.t81> [--json]
t81 ir export <file.t81> [--json] [-o <file>]
t81 c <subcommand> [args]
t81 c compile <input.c> [-o <output>] [options]
t81 c compile <file.c> [-o <file.mlir>] [--emit mlir] [--mode <compat|dcp>] [--dialect <standard|t81>] [--no-comments]
t81 rust <subcommand> [args]
t81 rust compile <input.rs> [-o <output>] [options]
t81 rust compile <file.rs> [-o <file.mlir>] [--emit mlir] [--mode <compat|dcp>] [--dialect <standard|t81>] [--no-comments]
t81 python <subcommand> [args]
t81 python compile <input.py> [-o <output>] [options]
t81 llvm <subcommand> [args]
t81 llvm compile <input.tisc|input.t81> -o <output> [options]
t81 llvm compile <file.t81|file.tisc> [-o <file.ll|file.bc>] [--bitcode] [--no-comments]
t81 mlir <subcommand> [args]
t81 mlir <subcommand> <input> [-o <output>] [options]
t81 mlir compile <file.t81|file.tisc> [-o <file.mlir>] [--mode <compat|dcp>] [--dialect <standard|t81>] [--no-comments]
t81 mlir lower <file.mlir> [-o <file.ll>]
t81 mlir pipeline <file.t81|file.tisc> [-o <file.ll>] [--mode <compat|dcp>] [--dialect <standard|t81>] [--no-comments]
t81 tier <info|check|gate> [args]
t81 tier info [--json]
t81 tier check <file.tisc> [--json]
t81 tier gate <file.tisc> --max-tier <n> [--json]
t81 tensor <subcommand> [args]
t81 tensor canonize <file>
t81 tensor hash <file> [--json]
t81 tensor inspect <model.t81w> [--json]
t81 weights import <file> [-o <out>] [--format <fmt>]
t81 weights info <model.t81w> [--json]
t81 weights verify <model.t81w> [--json]
t81 weights export <model.t81w> --to-safetensors <out> [--json]
t81 weights quantize <input> --to-gguf <out>
t81 policy compile <file.apl> [-o <out>]
t81 policy validate <file.apl|file.axionb> [--json]
t81 policy run <file.apl|file.axionb> [--json]
t81 policy test <file.apl|file.axionb> --model-hash <hash> [--json]
t81 policy list [--json] [--dir <path>]
t81 axion status [--json]
t81 axion optimize [--tier N] [--json]
t81 axion simulate <file.tisc> [--json]
t81 axion explain <file.apl|file.axionb> [--json]
t81 axion snapshot [--json]
t81 axion snapshot-diff <lhs> <rhs> [--json]
t81 axion rollback --to <hash> [--json]
t81 axion log [--json] [--tail <n>]
t81 axion audit [--from <hash>] [--to <hash>] [--json]
t81 trace show <trace.txt> [--no-color]
t81 trace diff <trace1.txt> <trace2.txt> [--no-color]
t81 trace replay <file.tisc> <trace.txt> [--json]
t81 trace summary <trace.txt> [--json]
t81 trace stats <trace.txt> [--json]
t81 trace filter <trace.txt> [--opcode <name>] [--trap <name>] [--pc-start <n>] [--pc-end <n>] [--json]
t81 trace canonicalize <trace.txt> [-o <file>]
t81 trace export <trace.txt> [--format <json|csv>] [-o <file>]
t81 ui
t81 studio
t81 agent [--resume <f>] [--session <f>]
t81 project init <project_name>
t81 project build [file.t81]
t81 project run [file.t81] [--policy <p>]
t81 project test [options]
t81 repl [--weights-model <model.t81w|sha3-256:hash>] [--policy <policy.apl>]
t81 env check [--json]
t81 env doctor [toolchain|canonfs|vm] [--json]
t81 env paths [--json]
t81 env diag [--json]
t81 env toolchain [--json]
t81 env clean [--build-dir <path>] [--force] [--json]
t81 env feedback <submit|report> [options]
t81 internal pkg <subcommand> [args]
t81 internal benchmark [benchmark_runner_flags...]
t81 internal repro-hash [fixtures_dir]
t81 internal canonize-tensor <file>
t81 internal canonize-file <file> [--canonfs-root <path>]
t81 internal memory-stats [file]
t81 internal llama-run <model.gguf|sha3-256:hash> <prompt> --policy <policy.apl> [options]
t81 internal onnx-run <model.onnx> --policy <policy.apl> [options]
t81 completion bash|zsh|fish
t81 man [--install-dir <dir>]
t81 feedback submit --rating <1-5> [--note <text>] [--path <file>]
t81 feedback report [--path <file>]
```

### 4.2 `project`

```text
t81 project init <project_name>
t81 project build [file.t81]
t81 project run [file.t81] [--policy <policy.apl>]
t81 project test [options]
```

`project init` creates a project directory with `main.t81` and `README.md`.
`project build` compiles the project's T81 source to TISC bytecode via `code build`; if no file
is supplied it defaults to `main.t81` in the current working directory.
`project run` compiles (if needed) and executes via `code run`; if no file is supplied it defaults
to `main.t81` in the current working directory. It accepts `--policy` to attach
an Axion policy file.
`project test` delegates to `code test` and runs the project test suite through CTest.

### 4.10a `memory-stats`

```text
t81 internal memory-stats [file]
```

Shows memory pool configuration. If a file is supplied, the current implementation reports
runtime memory footprint, allocation counters, and peak pool usage after execution.

### 4.11 `test`

```text
t81 code test [options] [-- <ctest args...>]
t81 code test --build-dir <path>
t81 code test --filter <regex>
t81 code test --json
t81 code test --list
```

Runs project tests through CTest.
`--json` uses schema `t81.test.v1` and includes a summary block.

### 4.12 `doctor`

```text
t81 env doctor [toolchain|canonfs|vm] [--json]
```

Runs environment/toolchain readiness checks and prints actionable fixes.
Optional scopes narrow the checks to toolchain availability, CanonFS readiness, or VM/build readiness.
`--json` uses schema `t81.doctor.v1`.

### 4.12a `env check` / `env paths` / `env diag` / `env toolchain`

```text
t81 env check [--json]
t81 env paths [--json]
t81 env diag [--json]
t81 env toolchain [--json]
```

`env check` is a quick pass/fail readiness probe: exits 0 if the build environment is ready,
1 if not. Minimal output by default; `--json` uses schema `t81.env-check.v1`.
`env paths` reports important working directories. `env diag` aggregates repo/build discovery,
toolchain readiness, CanonFS readiness, and Axion state with schema `t81.env-diag.v1`.
`env toolchain` probes common developer tools with schema `t81.env-toolchain.v1`.

### 4.13 `fmt`

```text
t81 code fmt [options] <file...>
t81 code fmt --check <file...>
t81 code fmt --json <file...>
t81 code fmt --version
```

Normalizes whitespace and applies parser-aware `.t81` indentation formatting.
For `.t81`, formatting runs syntax validation before and after rewrite and enforces idempotence.
`--json` uses schema `t81.fmt.v1`.

### 4.14 `pkg` (labs)

```text
t81 internal pkg <subcommand> [args]
t81 internal pkg init [package_name]
t81 internal pkg check [package.t81] [--json]
```

Creates/validates `package.t81`.
This surface is currently experimental and not part of the default core help view.
`pkg check --json` uses schema `t81.pkg-check.v1`.

### 4.15 `benchmark`

```text
t81 internal benchmark [vm|canonfs|weights|determinism] [benchmark_runner_flags...]
```

Runs benchmark runner with forwarded benchmark flags.
Optional subsystem selectors expand to benchmark filters for common suites:
`vm`, `canonfs`, `weights`, and `determinism`.

### 4.16 `weights`

```text
t81 weights <subcommand> [options]
t81 weights import <file> [-o <out>] [--format <fmt>]
t81 weights info <model.t81w> [--json]
t81 weights verify <model.t81w> [--json]
t81 weights export <model.t81w> --to-safetensors <out> [--json]
t81 weights quantize <input> --to-gguf <out>
```

Weight import/info/export/quantization helpers.
`weights info --json` uses schema `t81.weights-info.v1` and returns `ok: false` with
an `error` field on load failures.
`weights verify --json` uses schema `t81.weights-verify.v1`.
`weights export --json` uses schema `t81.weights-export.v1`.

### 4.17 `model`

```text
t81 model <subcommand> [options]
t81 model import <file> [--json] [--report] [--format <fmt>] [-o <out>] [--manifest <file>] [--hf-repo <id>] [--hf-revision <rev>] [--hf-local-dir <dir>]
t81 model diff <lhs> <rhs> [--json] [--mode <raw|normalized>]
t81 model resolve-hf [--local-dir <path>] [--repo <org/name>] [--revision <rev>] [--file <name>] [--json]
```

Review-oriented model-artifact intake helper built on top of the current
weights loaders.

`model import --json` uses schema `t81.model-import.v1`.
On success it emits basic artifact identity, provenance, and tensor inventory.
On failure it returns `ok: false` with an `error` field.
Optional `--hf-repo`, `--hf-revision`, and `--hf-local-dir` add provenance keys
`hf_repo`, `hf_revision`, and `hf_local_dir` without renaming existing keys.

`model resolve-hf` is local-only: it never opens a network socket and never
downloads from huggingface.co. `--local-dir` reads an `hf download --local-dir`
tree. `--repo` / `--revision` locate an existing Hub cache snapshot using
Hugging Face cache order: `HF_HUB_CACHE`, then `HF_HOME/hub`, then
`$XDG_CACHE_HOME/huggingface/hub`, then `~/.cache/huggingface/hub`. The command prefers
`model.safetensors`, then a single `.gguf`, then a single `.onnx`, records
sibling `config.json` / `tokenizer.json` when present, and emits
`t81.model-resolve-hf.v1` JSON with resolved paths, the weight SHA3-512, companion
presence, and the next import commands. Missing directories, snapshots, or
weight files fail closed.
Download from huggingface.co stays an operator-side `hf download` step.
The tiny example `examples/ai-and-inference/model-load-canonfs/run_real_hf_tiny_model.sh`
calls `resolve-hf` against a local directory. Default CI uses the checked-in
`tests/fixtures/hf-local-intake` directory and does not fetch Hub artifacts.
That fixture is a resolve/import test artifact, not a runnable
`t81_reference_vm` llama model. After resolve, import into a directory that
also holds sibling `config.json` / `tokenizer.json`. The emitted
`next_commands.weights_import` writes `-o model.t81w` in the current working
directory, which leaves those companions in the Hugging Face directory.
For `.gguf` inputs, the current import path also surfaces container-level
provenance such as the GGUF version and any embedded source checksum when
present.
`model import --manifest <file>` also writes a narrower persisted manifest
with schema `t81.model-manifest.v1`.
`model diff --json` uses schema `t81.model-diff.v1` and accepts either live
model artifacts or persisted `t81.model-manifest.v1` files on each side.
Current `model diff` behavior is representation-sensitive: it compares the
imported view that T81 sees today, not a cross-format semantic-normalization
layer.
Both raw and normalized diff results now also surface provenance-key deltas as
review context.
They also emit aggregate summary counts so reviewers can quickly tell how many
tensors or provenance keys changed before reading the detailed arrays.
`model diff --json --mode normalized` is an opt-in experimental path with
schema `t81.model-diff-normalized.v1`. It currently admits only a narrow,
explicit normalization rule set and should not be read as general semantic
equivalence across formats.
Normalized results include `normalized_matches` plus
`normalized_match_reasons`, a per-tensor map from tensor name to the rule id
that admitted the match.

Current contract reference:
`docs/reference/contracts/MODEL_IMPORT_V1_CONTRACT.md`

Machine-readable schema:
`spec/rfcs/RFC-00D3-model-import-result-schema.json`

Persisted manifest contract:
`docs/reference/contracts/MODEL_MANIFEST_V1_CONTRACT.md`

Persisted manifest schema:
`spec/rfcs/RFC-00D3-model-manifest-schema.json`

Diff result contract:
`docs/reference/contracts/MODEL_DIFF_V1_CONTRACT.md`

Normalized diff contract:
`docs/reference/contracts/MODEL_DIFF_NORMALIZED_V1_CONTRACT.md`

Diff result schema:
`spec/rfcs/RFC-00D3-model-diff-result-schema.json`

Normalized diff schema:
`spec/rfcs/RFC-00D3-model-diff-normalized-result-schema.json`

### 4.18 `policy`

```text
t81 policy <subcommand> [options]
t81 policy compile <file.apl> [-o <out>]
t81 policy run <file.apl|file.axionb> [--json]
t81 policy test <file.apl|file.axionb> --model-hash <hash> [--json]
t81 policy list [--json] [--dir <path>]
```

Policy compile/validation helpers. Policies are written in APL (Axion Policy Language), an
s-expression dialect rooted at `(policy ...)` — e.g. `(policy (tier 1))`, `(policy (tier 1) (require-axion-event (reason "defer-path:config/**")))`.

`policy compile` compiles an `.apl` source file to a binary `.axionb` artifact.
`policy list` recursively scans `<dir>` (default: current directory) for `.apl` policy files
and prints their paths. `--json` uses schema `t81.policy-list.v1`.
`policy run --json` uses schema `t81.policy-run.v1`.
`policy test --json` uses schema `t81.policy-test.v1`.
Human-readable success prints `Status: VALID`. The command accepts hashes listed in `allowed-tensor-hashes` or `allowed-ternary-model-hashes`.

### 4.17a `axion`

```text
t81 axion status [--json]
t81 axion optimize [--tier N] [--json]
t81 axion simulate <file.tisc> [--json]
t81 axion explain <file.apl|file.axionb> [--json]
t81 axion snapshot [--json]
t81 axion snapshot-diff <lhs> <rhs> [--json]
t81 axion rollback --to <hash> [--json]
t81 axion log [--json] [--tail <n>]
t81 axion audit [--from <hash>] [--to <hash>] [--json]
```

Axion governor and policy-diagnostics helpers.
`axion status` reports current governor state plus any detected issues such as a missing
state file or a recorded active snapshot that no longer exists.
`axion optimize` captures a fresh snapshot, records the requested tier, and reports manifest
delta counts against the previous active snapshot.
`axion log` reads the persisted Axion state from `<canonfs-root>/axion/state.json` and
prints the current tier, active snapshot, and recent snapshot history. `--tail <n>` limits
output to the last `n` entries. `--json` uses schema `t81.axion-log.v1` and currently reports
`receipt_persistence: "not_persisted"` because receipt storage is not implemented in the current
release line.
`axion audit` defaults to diffing the recorded active snapshot against the latest snapshot,
which makes it useful as a quick “what changed since last governor state” check. The JSON surface
also reports `receipt_persistence: "not_persisted"` for the same reason.
`axion explain --json` uses schema `t81.axion-explain.v1`.
`axion status --json` uses schema `t81.axion-status.v1`.
`axion optimize --json` uses schema `t81.axion-optimize.v1`.
`axion simulate --json` uses schema `t81.axion-simulate.v1`.
`axion audit --json` uses schema `t81.axion-audit.v1`.
`axion snapshot-diff --json` reuses schema `t81.canonfs-snapshot-diff.v1`.

### 4.18 `trace`

```text
t81 trace <subcommand> [args]
t81 trace show <trace.txt> [--no-color]
t81 trace diff <trace1.txt> <trace2.txt> [--no-color]
t81 trace replay <file.tisc> <trace.txt> [--json]
t81 trace summary <trace.txt> [--json]
t81 trace stats <trace.txt> [--json]
t81 trace filter <trace.txt> [--opcode <name>] [--trap <name>] [--pc-start <n>] [--pc-end <n>] [--json]
t81 trace canonicalize <trace.txt> [-o <file>]
t81 trace export <trace.txt> [--format <json|csv>] [-o <file>]
```

Trace inspection and export utilities.
`trace export --format json` emits entries with schema `t81.trace-export-entry.v1`.
`trace replay` expects a clean trace file; `t81 code run <file.tisc> -o <trace>` produces the intended input.
If the trace file cannot be opened, `trace replay --json` returns `kind: "open_error"` without extra human-readable stderr noise.
`trace summary --json` uses schema `t81.trace-summary.v1`.
`trace filter --json` uses schema `t81.trace-filter.v1`.
`trace canonicalize` normalizes ad hoc traces into replay-safe canonical form.

### 4.18a `canonfs`

```text
t81 canonfs put-file <file> [--canonfs-root <path>]
t81 canonfs put-tensor <file> [--canonfs-root <path>]
t81 canonfs ls [--json] [--canonfs-root <path>]
t81 canonfs get <sha3-256:hash> [-o <file>] [--json] [--canonfs-root <path>]
t81 canonfs stat <sha3-256:hash> [--json] [--canonfs-root <path>]
t81 canonfs verify <sha3-256:hash> [--json] [--canonfs-root <path>]
t81 canonfs snapshot [--json] [--canonfs-root <path>]
t81 canonfs snapshot-diff <lhs> <rhs> [--json] [--canonfs-root <path>]
t81 canonfs rollback --to <hash> [--dry-run] [--json] [--canonfs-root <path>]
t81 canonfs gc [--dry-run] [--json] [--canonfs-root <path>]
t81 canonfs fsck [--json] [--canonfs-root <path>]
t81 canonfs repair [--dry-run] [--json] [--canonfs-root <path>]
```

CanonFS inspection and snapshot tooling.
`canonfs ls --json` uses schema `t81.canonfs-list.v1`.
`canonfs get --json` uses schema `t81.canonfs-get.v1`.
`canonfs stat --json` uses schema `t81.canonfs-stat.v1`.
`canonfs verify --json` uses schema `t81.canonfs-verify.v1`.
`canonfs snapshot-diff --json` uses schema `t81.canonfs-snapshot-diff.v1`.
`canonfs snapshot` records canonical manifest state and mutable metadata without duplicating the immutable object store.
Symlinked paths under the CanonFS root are rejected by `snapshot`, `rollback`, and related audit flows.
`canonfs rollback --dry-run` previews the target snapshot without mutating HEAD.
`canonfs gc --dry-run` previews removable objects; `--json` uses schema `t81.canonfs-gc.v1`.
`canonfs fsck --json` uses schema `t81.canonfs-fsck.v1` and validates object/blob readability plus snapshot manifests.
`canonfs repair --json` uses schema `t81.canonfs-repair.v1` and removes legacy snapshot-local
`objects/` trees created by older snapshot implementations.

### 4.18b `determinism`

```text
t81 determinism verify [dir]
t81 determinism verify-run <file.tisc> [--policy <policy.apl>] [--json]
t81 determinism certify <file.tisc> [--policy <policy.apl>] [--json]
t81 determinism explain <file.tisc> [--policy <policy.apl>] [--json]
t81 determinism hash <file> [--json]
t81 determinism trace-hash <trace.txt> [--json]
t81 determinism diff <lhs> <rhs> [--json]
t81 determinism diff-trace <lhs> <rhs> [--json]
t81 determinism multi-run <file.tisc> --count <n> [--policy <policy.apl>] [--json]
```

Determinism verification and artifact hashing tools.
`determinism verify-run --json` uses schema `t81.determinism-verify-run.v1`.
`determinism certify --json` uses schema `t81.determinism-certificate.v1`.
`determinism explain --json` uses schema `t81.determinism-explain.v1`.
`determinism hash --json` uses schema `t81.determinism-hash.v1`.
`determinism trace-hash --json` uses schema `t81.determinism-trace-hash.v1`.
`determinism diff --json` uses schema `t81.determinism-diff.v1`.
`determinism diff-trace --json` uses schema `t81.determinism-trace-diff.v1`.
`determinism multi-run --json` uses schema `t81.determinism-multi-run.v1`.
`determinism verify` checks a `baseline.json` directory when one is supplied; otherwise it falls
back to the existing reproducibility fixture gate.

`determinism baseline` scans a directory for `.tisc` files, executes each artifact once, and writes
artifact/output/trace SHA3-512 hashes to `baseline.json`; `--json` uses schema
`t81.determinism-baseline.v1`.

### 4.18c `vm`

```text
t81 vm run <file.tisc> [--policy <policy.apl>] [-o <trace.txt>]
t81 vm debug <file.tisc> [--policy <policy.apl>]
t81 vm trace <file.tisc> [--policy <policy.apl>] [-o <trace.txt>]
t81 vm step <file.tisc> [--policy <policy.apl>] [--count <n>] [--json]
t81 vm regs <file.tisc> [--policy <policy.apl>] [--steps <n>] [--json]
t81 vm stack <file.tisc> [--policy <policy.apl>] [--steps <n>] [--limit <n>] [--json]
t81 vm mem <file.tisc> --addr <n> [--policy <policy.apl>] [--steps <n>] [--json]
t81 vm state <file.tisc> [--policy <policy.apl>] [--json]
t81 vm profile <file.tisc> [--policy <policy.apl>] [--json]
t81 vm explain-trap <file.tisc> [--policy <policy.apl>] [--json]
```

VM-oriented entry points for execution, replay-safe trace capture, debugging, and final-state reporting.
`vm step --json` uses schema `t81.vm-step.v1`.
`vm regs --json` uses schema `t81.vm-regs.v1`.
`vm stack --json` uses schema `t81.vm-stack.v1`.
`vm mem --json` uses schema `t81.vm-mem.v1`.
`vm state --json` uses schema `t81.vm-state.v1`.
`vm profile --json` uses schema `t81.vm-profile.v1`.
`vm explain-trap --json` uses schema `t81.vm-trap-explain.v1`.

### 4.18d `tisc`

```text
t81 tisc disasm <file.tisc>
t81 tisc validate <file.tisc> [--json]
t81 tisc stats <file.tisc> [--json]
t81 tisc encode <file.base81> [-o <out.tisc>] [--json]
t81 tisc decode <file.tisc> [-o <out.base81>] [--json]
t81 tisc diff <a.tisc> <b.tisc> [--json]
```

TISC-oriented artifact inspection commands.
`tisc validate --json` uses schema `t81.tisc-validate.v1`.
`tisc stats --json` uses schema `t81.tisc-stats.v1`.
`tisc encode --json` uses schema `t81.tisc-encode.v1`.
`tisc decode --json` uses schema `t81.tisc-decode.v1`.
`tisc diff` compares two TISC artifacts at the instruction level; exits 0 if identical, 1 if they differ.
`tisc diff --json` uses schema `t81.tisc-diff.v1`.

### 4.18e `ir`

```text
t81 ir show <file.t81>
t81 ir dump <file.t81>
t81 ir validate <file.t81> [--json]
t81 ir export <file.t81> [--json] [-o <file>]
```

Prints or exports frontend IR after parse + semantic analysis and before final bytecode emission.
`ir validate --json` uses schema `t81.ir-validate.v1`.
`ir export --json` uses schema `t81.ir-export.v1`.

### 4.18f `tier`

```text
t81 tier info [--json]
t81 tier check <file.tisc> [--json]
t81 tier gate <file.tisc> --max-tier <n> [--json]
```

Cognitive tier inspection and policy-gating helpers.
`tier info --json` uses schema `t81.tier-info.v1`.
`tier check --json` uses schema `t81.tier-check.v1`.
`tier gate --json` uses schema `t81.tier-gate.v1`.

### 4.19 `llama-run` (experimental)

```text
t81 internal llama-run <model.gguf|sha3-256:hash> <prompt> --policy <policy.apl> [options]
```

Options:

- `--max-tokens <n>`
- `--seed <n>`
- `--threads <n>`
- `--temperature <x>`
- `--top-k <n>`
- `--top-p <x>`
- `--expected-model-hash <h>`
- `--canonfs-root <path>`

This path is governed non-DCP (DEC-003). The adapter hashes the model and
evaluates `--policy` before loading the GGUF into llama.cpp. Default builds
omit it. Enable it in a separate directory:

```bash
git submodule update --init third_party/llama.cpp
cmake -S . -B build-llama -DT81_ENABLE_LLAMA_CPP=ON
cmake --build build-llama --target t81 -j4
```

`t81 ai backend capabilities` reports `llama.cpp.available: true` only in that
build. `t81 ai inference run --mode reproducible_nondeterministic` dispatches to
the same governed adapter when it is present and requires `--policy`. When the
adapter is absent, inference fails closed with
`preferred_gguf_runtime_unavailable_in_this_build`. Admitted
`t81 ai task *-fixed` commands stay on `t81_reference_vm`.

### 4.20 `onnx-run` (experimental)

```text
t81 internal onnx-run <model.onnx> --policy <policy.apl> [options]
```

Options:

- `--expected-model-hash <h>`

This command requires `--policy`, hashes the local ONNX model, and emits
receipt-shaped JSON. It is governed non-DCP / statistical and is absent from
default builds unless configured with `-DT81_ENABLE_ONNX_RUNTIME=ON`.
The first slice is a zero-input smoke test: declared inputs are zero-filled,
and the receipt records `execution_kind: zero_input_smoke`. Caller tensor
binding is not implemented. `t81 model import` v1 formats remain
`safetensors` / `bitnet` / `gguf`.

### 4.21 `completion`

```text
t81 completion <bash|zsh|fish>
```

Prints shell completion script to `stdout`.

### 4.21 `artifact`

```text
t81 artifact <action> [args]
```

Fixed-schema helpers for the admitted `*-fixed` task family. `write-record`, `write-store-record`, `store-record`, `validate-record`, and `store-bundle` reject CanonFS refs that are not canonical `sha3-256:` CanonHash81 values.

```text
t81 artifact write-record --schema <schema-id> --out <file> --field key=value [--field key=value ...]
t81 artifact write-store-record --schema <schema-id> --field key=value [--field key=value ...] [--canonfs-root <path>]
t81 artifact store-bundle --schema <schema-id> --field key=value [--field key=value ...] [--canonfs-root <path>]
t81 artifact validate-record <file|sha3-256:hash> --schema <schema-id> [--canonfs-root <path>]
t81 artifact store-record --schema <schema-id> --file <path> [--canonfs-root <path>]
t81 artifact read-field <file|sha3-256:hash> --schema <schema-id> --field <name> [--canonfs-root <path>]
```

Run `t81 help artifact` for the supported schemas and field lists.

### 4.22 `c`

```text
t81 c compile <file.c> [-o <file.mlir>] [--emit mlir] [--mode <compat|dcp>] [--dialect <standard|t81>] [--no-comments]
```

Experimental C-subset frontend. **Opt-in:** default builds leave this OFF;
reconfigure with `-DT81_ENABLE_C_FRONTEND=ON -DT81_ENABLE_MLIR=ON -DT81_ENABLE_LLVM=ON`.

Current subset v0:

- exactly one entry function: `int main()`
- additional `int` helper functions with `int` parameters
- local `int` variables with initializers
- no separate prototypes or `extern` declarations
- no variadic helpers
- same-translation-unit calls without recursion
- integer literals, fixed local `int[N]` arrays with compile-time constant indexing, assignment, statement-only `++` / `--`, arithmetic, bitwise integer ops, comparisons, logical `!` / `&&` / `||`, and loop-local `break` / `continue`
- compound blocks, `if`, `while`, `for`, and reachable `return`

Behavior notes:

- unsupported constructs fail closed with explicit diagnostics
- only `--emit mlir` is supported in v0
- `--dialect=t81` routes accepted programs through the custom `t81.*` MLIR surface

### 4.23 `llvm`

```text
t81 llvm compile <file.t81|file.tisc> [-o <file.ll|file.bc>] [--bitcode] [--no-comments]
```

**Opt-in:** requires `-DT81_ENABLE_LLVM=ON`. Compiles TISC input to LLVM IR text
by default, or LLVM bitcode when `--bitcode` is present.

Options:

- `-o`, `--output <file>`
- `--bitcode`
- `--no-comments`

### 4.24 `mlir`

```text
t81 mlir compile <file.t81|file.tisc> [-o <file.mlir>] [--mode <compat|dcp>] [--dialect <standard|t81>] [--no-comments]
t81 mlir lower <file.mlir> [-o <file.ll>]
t81 mlir pipeline <file.t81|file.tisc> [-o <file.ll>] [--mode <compat|dcp>] [--dialect <standard|t81>] [--no-comments]
```

**Opt-in:** requires `-DT81_ENABLE_MLIR=ON` and `-DT81_ENABLE_LLVM=ON`.

MLIR frontend and lowering surface.

- `compile` emits MLIR text.
- `lower` lowers an existing `.mlir` file to LLVM IR text.
- `pipeline` performs one-shot TISC → MLIR → LLVM IR lowering.

Options:

- `-o`, `--output <file>`
- `--mode <compat|dcp>`
- `--dialect <standard|t81>`
- `--no-comments`

Behavior notes:

- `--mode=dcp` emits `func.call @t81_dmath_*` and module attributes that identify
  `t81_dmath_runtime` as the runtime support library.
- `--dialect=t81` emits custom `t81.*` ops for register access, direct
  immediate-address memory `Load`/`Store` traffic, and stack-semantic
  `Push`/`Pop` lowering before converting them back to standard MLIR.

### 4.25 `man`

```text
t81 man [--install-dir <dir>]
```

Shows embedded manpage text or installs `t81.1`.

### 4.26 `feedback`

```text
t81 feedback submit --rating <1-5> [--note <text>] [--path <file>]
t81 feedback report [--path <file>]
```

Local CLI UX feedback loop.
Submit writes JSONL entries with schema `t81.feedback.v1`.
Report emits schema `t81.feedback-report.v1`.

### 4.27 `mcp`

```text
t81 mcp <action> [options]
t81 mcp init [--root PATH] [--force] [--json]
t81 mcp init --ternaryos [--ternaryos-policy PATH] [--ternaryos-agent ID]
t81 mcp serve [--root PATH]...
t81 mcp help
```

Starts the zero-dependency native C++ JSON-RPC 2.0 stdio MCP server exposing 17 tools (governance/policy gating, read-only `t81.policy_preflight`, read-only `t81.receipt_inspect`, CanonFS fsck, atomic `SHA3-512` transactions with `expected_read_hashes` and `agent_advisory`, narrowed TISC subgraph verification/execution, and Dual-Rail `t81.diff_check` / `t81.memory_search` / `t81.adapter_apply`). Use `t81 mcp init --root .` to scaffold a starter `axion_root.apl` and print client config, or `t81 hook eval --policy axion_root.apl` for `PreToolUse` path/command hooks. Each file path is confined to a `--root` directory (the working directory when `--root` is omitted) after `..` and symlink resolution. Percent-encoded dots and slashes are literal name characters, and an embedded NUL is rejected. `t81.run_subgraph` and `t81.tx_commit` require a policy file. See [MCP serve and WeightsLoad migration](../../how-to/migration/mcp-serve-weightsload-fail-closed.md).

`t81.tx_begin` accepts either `target_path` (one file) or `target_paths` (an all-or-nothing group). `t81.tx_commit` evaluates path rules (`allow-path:`, `defer-path:`, `deny-path:`) before falling back to hash allowlists. Its verdicts are `+1` (publish), `0` (quarantine in CanonFS under `quarantine_canonfs_ref`), and `-1` (deny). Every verdict seals a signed RFC-00D4 receipt.

To inspect the evidence offline, run `t81 receipt inspect --ledger <dir>` or `t81 receipt inspect --bundle <dir>`. Add `--json` for the `t81.receipt-inspect.v1` schema. Add `--dump-out <dir>` to extract quarantined blobs, which are checked against their recorded SHA3-512 values. The Python entry point `t81-inspect` renders the same data as HTML.

`t81 mcp serve --ternaryos-policy <apl> [--ternaryos-agent <id>]` adds two opt-in tools, `t81.ternaryos_commands` and `t81.ternaryos_shell`. The shell tool runs as an agent under that policy, and named sessions are stored in `.t81_ternaryos/` under the first root. The server reads that policy once at startup, and the other MCP tools cannot write to the policy file or to `.t81_ternaryos/`. `t81.tx_begin` refuses those paths as targets. At most 32 named sessions can be created.

`t81 mcp init --ternaryos` creates a starter `ternaryos.apl` and adds `--ternaryos-policy` to the printed client config. This policy is separate because `axion_root.apl` allows only host commands. Pass `--ternaryos-policy` to use an existing policy inside `--root`, and `--ternaryos-agent` to set the agent id. With `--json`, the output also includes `ternaryos_policy` and `ternaryos_policy_created`.

### 4.28 `enclave`

```text
t81 enclave run --payload <ref|file> --policy <apl> [--efi <BOOTAA64.EFI>] [--timeout <s>] [--dry-run] [--json]
```

Experimental headless AArch64 TernaryOS enclave runner (Governed non-DCP). It is **not** a general-purpose OS and is **not** covered by `t81 env doctor`.

Requires `--payload` (a T81Lang or TISC file, or a `sha3-256:` CanonFS ref) and a valid `.apl` `--policy`. The runner checks the policy's command, path, and program-pin rules, runs the payload twice in T81VM, and then boots the slice6 guest under QEMU with EDK2 firmware. The guest runs a bounded subset of TISC in EL1, and its result must match T81VM. The output is `t81.enclave-run.v1` with an unsigned SHA3-512 receipt.

`--dry-run` reports the payload status, the planned QEMU command, and the policy digest without launching the guest. For a resolved payload it also runs T81VM and reports `guest_supported`, with `guest_unsupported_reason` when the guest cannot run it. Repeat `--input <value>` to pass values to a `main` with parameters. `--efi` defaults to `T81_TERNARYOS_EFI` or `<build>/ternaryos/qemu_slice6/BOOTAA64.EFI`. `--timeout` bounds the guest (default 60 seconds). `--allow-host-exec` falls back to host T81VM when the guest subset cannot run the payload. See `t81 help enclave`.

### 4.29 `hook`

```text
t81 hook eval --policy <file.apl> [--root <dir>] [--json|--text] [--trit-exit-codes]
```

PreToolUse hook bridge for coding agents. It reads a PreToolUse JSON object on stdin (`file_path`/`path` or `command`/`cmd`), evaluates the Axion `.apl` path and command rules (`allow-path`, `defer-path`, `deny-path`, `allow-cmd`, `defer-cmd`, `deny-cmd`), and emits `t81.hook-eval.v1`.

Exit code `0` means Allow. Exit code `2` means Defer or Deny, and the hook fails closed. Hosts must read the JSON `trit` (`+1` Allow, `0` Defer, `-1` Deny) and `decision` fields to tell a deferral from a denial. Scripts that need separate exit codes can pass `--trit-exit-codes`, which uses `0` for Allow, `2` for Defer, and `1` for Deny. Keep the default for Claude Code PreToolUse hooks, which block only on exit code `2`.

```bash
echo '{"tool_input":{"command":"git push origin main"}}' | \
  ./build/t81 hook eval --policy axion_root.apl --root . --json
```

### 4.30 `receipt`

```text
t81 receipt <action> [options]
```

Inspects, verifies, resolves, and exports RFC-00D4 Ed25519 receipt ledgers and CanonFS quarantines. A valid signature or hash establishes integrity and custody. It does not establish that the recorded provenance is true.

| Action | Required arguments | Purpose |
| :--- | :--- | :--- |
| `inspect` | none (optional `--ledger <dir>` or `--bundle <dir>`) | Verify CanonFS object integrity, Ed25519 signatures, and quarantine state. Filter with `--receipt` or `--quarantine`; extract quarantined blobs with `--dump-out <dir>`. |
| `export` | `--receipt <hex_ref> --out <dir>` | Export a self-contained offline receipt bundle. |
| `diff` | `--quarantine <hex_ref> --root <dir>` | Show the live versus quarantined diff with the agent's justification and alternatives. |
| `approve` | `--quarantine <hex_ref> --root <dir>` | Approve a `trit=0` quarantine and materialize its changes atomically. |
| `reject` | `--quarantine <hex_ref>` | Reject a `trit=0` quarantine and seal a signed rejection receipt. |
| `grant-elevation` | `--agent-id <id> --scope-glob <glob> --policy <apl>` | Seal an RFC-00D9 capability elevation grant. Optional `--max-uses` and `--expires-utc` bound it. |
| `revoke-elevation` | `--grant-ref <hex_ref>` | Permanently revoke an RFC-00D9 grant. |
| `verify-elevation` | `--grant-ref <hex_ref> --policy <apl>` | Verify a grant's signature, policy binding, expiry, budget, and revocation status. |
| `verify-handoff` | `--bundle <handoff.json> --pubkey <key_id>=<pem>` | Recompute the handoff digest and verify Ed25519/PQC signatures. JSON `"verified"` flags are ignored. |
| `verify-envelope` | `--envelope <sig_envelope.json> --payload <file> --pubkey <key_id>=<pem>` | Verify a `t81.sig-envelope.v1` signature envelope against the signed payload and public keys. |
| `verify-packet` | `--packet <dir>` | Verify a SHA3-512 `t81.eval-packet-manifest.v1` evidence packet offline. |

Every action accepts `--json`. Signing actions accept `--key <priv.pem>` and `--approver <id>`, and `approve`, `reject`, and `grant-elevation` also accept `--require-distinct-approver`. Run `t81 help receipt` for the full option list. Locked output schemas are listed in [`docs/governance/SUBSTRATE_CONTRACTS.json`](../../governance/SUBSTRATE_CONTRACTS.json). Quarantine resolution is specified in [`TRIT0_QUARANTINE_RESOLUTION_V1_CONTRACT.md`](../../reference/contracts/TRIT0_QUARANTINE_RESOLUTION_V1_CONTRACT.md).

### 4.31 `ternaryos`

```text
t81 ternaryos <action> [options]
```

Experimental non-interactive TernaryOS shell and guest tools. Every action accepts `--json`.

| Action | Arguments | Purpose |
| :--- | :--- | :--- |
| `commands` | none | List shell commands and the capability each one needs. |
| `shell` | `--exec <cmd>` or `--script <file\|->` | Run governed shell commands on the host. Optional `--session <dir>`, `--policy <apl>`, `--root <dir>`, `--principal agent\|operator`, `--agent-id <id>`, `--keep-going`, and `--out <file>`. |
| `guest` | `--exec <cmd>` or `--script <file\|->` | Boot the slice6 guest, run the commands, and power off. Optional `--program [name=]<file\|ref>`, `--session <dir>`, `--policy`, `--efi`, `--qemu`, `--firmware`, `--firmware-vars`, `--timeout <s>`, `--base-store <img>`, `--log <file>`, and `--out <file>`. |
| `store` | `--program [name=]<file\|ref> --out <img>` | Build a guest store image with up to four programs. `--autorun` runs them at boot. Optional `--session <dir>`, `--input <name>=<value>`, `--policy`, and `--base-store <img>`. |
| `image` | `--out <img>` | Build a bootable guest disk image from `--efi`. |
| `verify` | `<receipt.json>` | Check the digest of an unsigned TernaryOS receipt. |

The host shell stores objects in CanonFS and runs programs in T81VM under the session policy. Agents get the `read`, `write`, and `run` capabilities. Operators also get `export`, `remove`, `service`, and `elevate`. The principal is declared by whoever launches the command. Policy files can adjust this with `ternaryos-grant:<cap>`, `ternaryos-deny:<cap>`, `ternaryos-max-tier:<1-5>`, and `ternaryos-agent:<id>` reasons. A `--session` directory keeps state between runs and stays bound to its policy and principal. `guest`, `store`, and `t81 enclave run` also honor `ternaryos-deny:run`.

When `--root` is set, a relative `--session` path is resolved inside that root. A session keeps its newest 64 receipts and 16 checkpoints. With `--session <dir>`, `guest` and `store` take their programs from that host session and use its policy.

A `main` with `i32`, `bool`, or `T81String` parameters takes its values after the program name, as in `run add.tisc 2 3`. The receipt records those values.
 Guest programs use a subset of TISC covering integers, booleans, string literals, `Option`, and `Result`. Each one is checked against T81VM before it is stored, and guest results are compared with T81VM again. Receipts are unsigned SHA3-512 digests. The Python module `t81.ternaryos` wraps these commands. Output schemas, policy directives, and the tier budget are specified in the [TernaryOS contract](../../reference/contracts/ternaryos/README.md).

```bash
./build/t81 ternaryos shell --session ./session --exec "import main.t81" \
  --exec "compile main.t81" --exec "run main.tisc" --json
```

## 5. Help Contract

Supported help forms. Help text is written to `stdout`, so piping works as expected:

```bash
./build/t81 --help # docs-smoke
./build/t81 help # docs-smoke
./build/t81 help code # docs-smoke
./build/t81 help code build # docs-smoke
./build/t81 code build --help # docs-smoke
./build/t81 help internal benchmark # docs-smoke
./build/t81 help code test # docs-smoke
./build/t81 help env doctor # docs-smoke
./build/t81 help code fmt # docs-smoke
./build/t81 help llvm # docs-smoke
./build/t81 help mlir # docs-smoke
./build/t81 help completion # docs-smoke
./build/t81 help man # docs-smoke
./build/t81 help feedback # docs-smoke
./build/t81 help advanced # docs-smoke
./build/t81 help labs # docs-smoke
```

Unknown help topics return non-zero.

## 6. Exit and Output Behavior

- `0` on success.
- `1` on usage/user input failures.
- `2` on environment/runtime tool execution failures for selected commands.
- command result output is written to `stdout`.
- diagnostics/errors are written to `stderr` and prefixed with `error:`.
- when `--json` is present and a command fails before emitting a domain-specific JSON result,
  the CLI emits `t81.error.v1` on `stdout`.
- domain-specific JSON payloads always include a top-level `schema` field.
- schema compatibility is tied to the canonical command family documentation,
  not to historical aliases or shorthand spellings.

Command-specific non-zero exits:

| Command | Exit Code | Meaning |
| :--- | :--- | :--- |
| `code test` | `2` | `ctest` not available, build metadata missing, or tests failed |
| `env doctor` | `2` | one or more readiness checks failed |
| `code fmt --check` | `2` | formatting drift detected |
| `code fmt` | `1` | invalid input or formatter write/read failures |
| `internal pkg check` | `2` | manifest invalid |
| `trace export` | `1` | invalid args/format/path |
| `weights info` | `1` | usage or file-loading failure |
| `policy run` | `1` | usage or policy parse/load failure |
| `env check` | `1` | one or more environment checks failed |
| `tisc diff` | `1` | programs differ (instruction-level mismatch) |
| `canonfs gc` | `1` | store not initialized or I/O failure |
| `completion` | `1` | unsupported shell or usage error |
| `man` | `2` | install directory/file write failure |
| `feedback` | `2` | feedback file read/write failure |

Runtime trap exit codes used by `t81 code run` / `t81 code debug`:

| Code | Meaning |
| :--- | :--- |
| `10` | Division fault |
| `12` | Bounds fault |
| `13` | Security fault |
| `14` | Decode fault |
| `15` | Explicit trap instruction |
| `16` | Type fault |
| `17` | Stack fault |
| `18` | Shape fault |
| `19` | Tier fault |

## 7. Known Command Validation Rules

- `check` / `lint` require `.t81`.
- `disasm` requires `.tisc`.
- `run` and `debug` require `.t81` or `.tisc`.
- `compile` accepts `.t81` and `.t81w`.
- `pkg init` enforces package name characters: alphanumeric, `_`, `-`.

## 8. Notes on Documentation Scope

This manual intentionally excludes deprecated or non-shipping flags.
If behavior changes, update this file in the same change set as the CLI implementation.

### 4.32 `rust`

```text
t81 rust compile <input.rs> [-o <output>] [options]
```

Experimental Rust-subset frontend.

Current status:

- requires `-DT81_ENABLE_RUST_FRONTEND=ON -DT81_ENABLE_C_FRONTEND=ON -DT81_ENABLE_MLIR=ON -DT81_ENABLE_LLVM=ON`
- also requires `rustc` on `PATH`
- current subset v0: `fn main() -> i32`, helper `i32` functions, local `let` / `let mut` bindings, fixed local `[i32; N]` arrays with compile-time constant indexing, assignment, integer literals, arithmetic, bitwise, comparisons, logical `!` / `&&` / `||`, `if` / `else`, `while`, same-file helper calls, and reachable `return`
- unsupported constructs fail closed with explicit diagnostics

### 4.33 `python`

```text
t81 python compile <input.py> [-o <output>] [options]
```

Experimental Python-subset frontend.

Current status:

- requires `-DT81_ENABLE_PYTHON_FRONTEND=ON -DT81_ENABLE_C_FRONTEND=ON -DT81_ENABLE_MLIR=ON -DT81_ENABLE_LLVM=ON`
- also requires `python3` on `PATH`
- current subset v0: `def main() -> int`, helper `int` functions, annotated local bindings, fixed local list literals with compile-time constant indexing, assignment, integer and boolean literals, arithmetic, bitwise, comparisons, logical `not` / `and` / `or`, `if` / `else`, `while`, same-file helper calls, and reachable `return`
- unsupported constructs fail closed with explicit diagnostics

