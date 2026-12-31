# T81 Project Boundaries

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [T81 Project Boundaries](#t81-project-boundaries)
  - [**Stable Core (Verified / Bounded Surfaces)**](#**stable-core-verified--bounded-surfaces**)
    - [What IS Stable Core:](#what-is-stable-core)
    - [Location:](#location)
    - [Status:](#status)
  - [**Experimental Frontier (Research-Grade)**](#**experimental-frontier-research-grade**)
    - [What IS Experimental:](#what-is-experimental)
    - [Location:](#location)
    - [Status:](#status)
    - [**Frozen / Non-Blocking Experimental Prototypes (Pruned from Core CI Gates)**](#**frozen--non-blocking-experimental-prototypes-pruned-from-core-ci-gates**)
  - [**Decision Criteria**](#**decision-criteria**)
    - [**Stable Core Addition Criteria:**](#**stable-core-addition-criteria**)
    - [**Experimental Retention Criteria:**](#**experimental-retention-criteria**)
    - [**Critical Boundary: Determinism vs Nondeterminism**](#**critical-boundary-determinism-vs-nondeterminism**)
      - [**Stable Core T81 Runtime: ALWAYS DETERMINISTIC (DCP-Bounded)**](#**stable-core-t81-runtime-always-deterministic-dcp-bounded**)
      - [**Experimental Research: MAY EXPLORE NONDETERMINISM**](#**experimental-research-may-explore-nondeterminism**)
  - [**Usage Guidelines**](#**usage-guidelines**)
    - [**For Stable Core Users:**](#**for-stable-core-users**)
    - [**For Researchers/Contributors:**](#**for-researcherscontributors**)
  - [**Project Positioning**](#**project-positioning**)
    - [**Primary Identity**: **"Deterministic AI Runtime"**](#**primary-identity**-**"deterministic-ai-runtime"**)
    - [**Secondary Identity**: **"AI Operating System Research"**](#**secondary-identity**-**"ai-operating-system-research"**)

<!-- T81-TOC:END -->


> **Research Posture Alignment:** Per [`AGENTS.md`](../AGENTS.md) and [`docs/releases/v4.1.0.md`](releases/v4.1.0.md), T81 Foundation is an experimental computing architecture and systems research platform. "Stable Core" denotes strictly verified, fail-closed, deterministic software surfaces. It is a research-runtime label, separate from commercial production readiness, general ternary superiority, and physical ternary hardware advantage.

## **Stable Core (Verified / Bounded Surfaces)**

### What IS Stable Core:
- **Deterministic VM**: Bit-exact reproducible interpreter execution + Dual-Rail `(P, N)` / `SBDR1T2D` fast paths (DCP Verified for interpreter path)
- **Axion Policy Engine**: Fail-closed pre-side-effect governance (Stable Bounded, governed non-DCP)
- **CanonFS**: Immutable content-addressed storage with the accepted `RFC-00D1` v1 interchange contract and provenance records (Stable Bounded, governed non-DCP)
- **Native C++ MCP Control Plane**: 17-tool JSON-RPC server (`t81 mcp init`/`serve`, `t81.receipt_inspect`, `t81.policy_preflight`) plus `t81 hook eval` PreToolUse bridge with `--root` jail and `tx_begin`/`tx_commit`/`tx_abort` isolation (Stable Bounded). Compact framing is defined by accepted [`RFC-00D8`](../spec/rfcs/RFC-00D8-mcp-compact-envelope.md) (2026-12-08).
- **Bounded AI OS-Object Family**: `assess-fixed`, `route-fixed`, `classify-fixed` (Frozen 3-member baseline)
- **Decision Bundles & Provider Evidence**: Accepted `RFC-00D4` bundles in `spec/rfcs/` (the companion profile [`docs/reference/rfcs/RFC-00D4-agent-receipt-handoff.md`](reference/rfcs/RFC-00D4-agent-receipt-handoff.md) stays a draft profile of that parent) and `M1` `ProviderGovernor` (`t81.provider.evidence.v1`, staged under `runtime/src/provider/`)

### Location:
- `runtime/src/core/`, `runtime/src/vm/`, `runtime/src/axion/`, `runtime/src/isa/`, `runtime/vm/`, `runtime/isa/`, `runtime/kernel/axion/`, `runtime/fs/`
- `cli/cli/core/` (essential CLI and native C++ MCP server)
- `include/t81/` (locked public APIs: `PUBLIC_API_LOCK.json` `v4.1.0`)
- `tests/cpp/` (core test suite)

### Status:
- **CTest inventory**: a local macOS arm64 build on 2026-12-29 listed 464 configured tests. The count depends on enabled build options. See [STATUS.md](reference/STATUS.md) and GitHub Actions for current results.
- **RFC-00D1 CanonFS interchange**: v1 JSON interchange contract accepted on 2026-12-06; archive/bundle export, symlink interchange, and live-sync remain out of scope for v1
- **TISC ISA v1.9.0**: Frozen specification (`PUBLIC_API_LOCK.json` `v4.1.0`; `t81==4.1.0`)

---

## **Experimental Frontier (Research-Grade)**

### What IS Experimental:
- **AI OS concepts**: Extended operating system features
- **Marketplace functionality**: Economic/transaction systems
- **Advanced governance**: Multi-tier policy frameworks
- **Hardware acceleration**: Ternary computing prototypes
- **Marketing demos**: Showcase and proof-of-concept

### Location:
- `research/experimental/` (research prototypes)
- `research/experiments/` and `research/ternaryos/` (experiments and the guest OS)
- `cli/experimental/` (experimental CLI features)
- `cli/experimental/bundle_tools/` (advanced bundle concepts)
- `cli/experimental/ai_tools/` (AI-specific tooling)
- `research/experimental/marketing_arguments/` (positioning materials)

### Status:
- **Not production-tested**: No comprehensive test coverage
- **Speculative features**: Forward-looking research
- **May change**: No API stability guarantees

### **Frozen / Non-Blocking Experimental Prototypes (Pruned from Core CI Gates)**

| Prototype / Draft | Classification | Rationale |
| :--- | :--- | :--- |
| **`Hanoi VM` (`research/experimental/hanoi/`)** | **Frozen / Non-Blocking Experimental** | Historical CWEB lineage retained for research continuity; outside DCP and non-blocking for core CI. |
| **Partial `c`/`rust`/`python` MLIR/LLVM subset lowerings** | **Frozen / Non-Blocking Experimental** | Source-inspected research lowerings; do not inherit CPA or DCP parity. |
| **Unratified Draft RFCs (`RFC-00D0`, `RFC-00D2`, `RFC-00D5`)** | **Frozen / Non-Blocking Experimental** | Design-led / informational proposals (`RFC-00D4` and `RFC-00D6` are ratified `Accepted — Governed non-DCP`). |

---

## **Decision Criteria**

### **Stable Core Addition Criteria:**
1. **Contract tests** covering the specified behavior, with deterministic verification where DCP status is claimed
2. **RFC approval** through formal process
3. **Demonstrated use case** backed by recorded evidence
4. **API stability** with backward compatibility
5. **Deterministic guarantees** - bit-exact reproducibility required

### **Experimental Retention Criteria:**
1. **Research value** for future development
2. **Clear documentation** of experimental nature
3. **No stable API dependencies** (isolated)
4. **Explicit disclaimers** in all user-facing materials
5. **May explore nondeterminism** - RESEARCH ONLY (never in production)

### **Critical Boundary: Determinism vs Nondeterminism**

#### **Stable Core T81 Runtime: ALWAYS DETERMINISTIC (DCP-Bounded)**
- **Guarantee**: Bit-exact reproducibility on surfaces verified in `DETERMINISM_SURFACE_REGISTRY.md`
- **Target Domains**: Regulated and high-assurance audit research (finance, healthcare, legal)
- **Use Cases**: Governed execution and verifiable audit trails
- **API Contract**: Deterministic execution guaranteed within DCP scope

#### **Experimental Research: MAY EXPLORE NONDETERMINISM**
- **Purpose**: Research and education only
- **Location**: `cli/experimental/nondeterministic_research.cpp`
- **Disclaimers**: Prominent warnings about experimental status
- **No Stable Core Use**: Never integrated into DCP-certified runtime paths
- **Educational Value**: Demonstrates WHY determinism matters

---

## **Usage Guidelines**

### **For Stable Core Users:**
- Use **stable core** components only
- Rely on **registry-verified** deterministic functionality
- Follow **RFC-governed** APIs (`PUBLIC_API_LOCK.json`)
- Expect **DCP-bounded deterministic guarantees**

### **For Researchers/Contributors:**
- **Experimental directory** available for exploration
- **Clear separation** from stable APIs
- **No stability guarantees** in experimental code
- **Contributions welcome** through RFC process

---

## **Project Positioning**

### **Primary Identity**: **"Deterministic AI Runtime"**
- **Accurate**: Describes what actually works
- **Tested**: Backed by the CTest suites and CI gates for each surface
- **Valuable**: Solves real governance and determinism problems

### **Secondary Identity**: **"AI Operating System Research"**
- **Aspirational**: Long-term research direction
- **Experimental**: No production guarantees
- **Optional**: For research and exploration only

This boundary clarification reduces confusion, focuses development effort, and sets clear user expectations.
