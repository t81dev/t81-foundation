# T81 Examples & Demonstrations

Welcome to the `examples/` directory for the **T81 Project** — a deterministic, ternary-native, policy-gated runtime for governed AI cognition.

## ⚡ Top 5 Verified Runnable Examples (`v4.1.0`)

Start here if you want runnable, end-to-end proofs verified on `main`:

| Example | What it proves | Command |
|---|---|---|
| **Native C++ MCP Server (`17` tools)** | Fail-closed policy gating, `SHA3-512` tx rollback, Dual-Rail diff/RAG/adapter, halting `TISC` subgraph | `python3 examples/research/agent-receipt-sidecar/test_native_mcp.py` |
| **Full-Stack VM Pipeline** | `CanonFS (SBDR1T2D) → Axion → TISC → T81VM → Dual-Rail TMatMul` + `SecurityFault` test | `./examples/research/full-stack-t81-pipeline/run_pipeline.sh` |
| **Ternary AI Primitives** | Dual-Rail RAG, flip-budget diffs, block-zero skip, Kleene policy (`5.9×` vs `int8`), `SBDR1` vs `Base-243` | `./examples/research/ternary-ai-primitives/run_primitives.sh` |
| **BitNet Safetensors Ingester** | Zero-dependency `BF16`/`F16`/`F32`/`I8` `.safetensors` → Dual-Rail + `SBDR1`/`SBDR1T2D` + `SHA3-512` manifest | `python3 examples/research/bitnet-verifiable-token/load_safetensors_bitnet.py --self-test` |
| **Heterogeneous CPU ↔ Metal GPU** | Zero-copy Apple Silicon Metal fused 32-layer Dual-Rail decode (`89.1 GB/s` on M2, bit-exact `CPU == GPU` `SHA3-512`) | `./examples/research/heterogeneous-dualrail/run_demo.sh --layers=8` |

---

This directory is not just a collection of disconnected demos; it is a **living map of progress**. It traces the evolution of T81 from foundational language primitives and strict determinism checks, through the Axion Governance Kernel's policy enforcement, all the way up to complex tensor inference and aspirational agentic systems. Whether you are validating bit-exact ternary arithmetic or exploring self-reflective, policy-gated AI models, these examples demonstrate how T81 enforces safety and determinism at the lowest levels of execution.

## 📊 Status Legend

To help set expectations regarding maturity and stability, examples are categorized using the following tags:

*   ✅ **Stable / Working:** Core features, basic math, verified governance execution, and fundamental data structures. Highly reliable.
*   ⚠️ **Partial / Work-in-Progress:** Complex model loading, deep C++ host integrations, and evolving Axion policy constraints. May require specific build flags.
*   🔥 **Experimental / Aspirational:** High-level agentic cognition, multi-agent consensus, and T81 "Genesis" concepts. Primarily for visionary exploration and architectural planning.
*   🧪 **Conformance / Test-only:** IR roundtripping, C-API testing, and strict determinism verification scripts.

## 🧭 Guided Navigation

Depending on your background and goals, we recommend the following learning paths:

*   **New Contributors & T81Lang Learners:**
    Start in `core-language/` to see basic syntax (`hello_world.t81`), native types (`data_types.t81`), and error handling (`option_result_match.t81`).
*   **Safety & Governance Researchers:**
    Dive into `governance/` to see the Axion Kernel in action. Start with `governance/governance-demo/governed_matmul.t81` to understand how mathematical operations are policy-gated, then review the `.apl` (Axion Policy Language) traces. This path also needs a `--weights-model` runtime model or the demo script.
*   **Cyber Defense / SOC Analysts (CISA Work Role 511):**
    Start with [`cyber-defense-analyst/`](cyber-defense-analyst/README.md) and [`docs/user-guide/quickstart/CYBER_DEFENSE_ANALYST_GUIDE.md`](../docs/user-guide/quickstart/CYBER_DEFENSE_ANALYST_GUIDE.md) for KEV/advisory fail-closed gating, `PreToolUse` shell triage, offline Ed25519 escalation packets, SIEM JSONL correlation feeds, and daily shift summaries.
*   **Emergency Broadcast / FCC Part 11 AI Airlock:**
    See `examples/fcc-eas-airlock/` (experimental AI-governance reference workbench; not an FCC Part 11 certified EAS encoder/decoder) for fail-closed CAP 1.2 validation, 47 CFR § 11.45 false-tone blocking, `trit=0` quarantine for AI-proposed alert translations, and offline Ed25519 audit bundles.
*   **AI/ML & Systems Engineers:**
    Explore `ai-and-inference/` and `model-load-canonfs/`. These examples demonstrate how T81 securely parses external `.safetensors` or `.gguf` weights, probes layers immutably via CanonFS, and executes tensor operations deterministically.
    For the current review-first model-artifact wedge, start with
    `ai-and-inference/model-artifact-review/README.md`.
*   **Architects & Visionaries:**
    Read `aspirational/T81Genesis.cpp` and explore the `system-integration-agi/` directory. These outline the ultimate North Star of T81: self-reflective, distributed, governed artificial general intelligence.

## 🌟 Standout Demonstrations

*   **The Governance Demo (`governance/governance-demo/`)** ✅
    Proves our core thesis: computation can be dynamically policy-gated. Run `bash examples/governance/governance-demo/run_governance_demo.sh` to see an Axion policy allow and deny the same weights-backed tensor program.
*   **Model Loading via CanonFS (`ai-and-inference/model-load-canonfs/`)** ⚠️
    Demonstrates bridging the outside world into T81's immutable storage (CanonFS). `run_real_hf_tiny_model.sh` resolves an already-local Hugging Face directory with `t81 model resolve-hf`, then imports beside copied `config.json` / `tokenizer.json`. Hub download stays an optional operator `hf download` step. Default CI uses the offline `tests/fixtures/hf-local-intake` fixture for resolve/import only.
*   **Model Artifact Review (`ai-and-inference/model-artifact-review/`)** ✅
    Shows the current artifact-intake wedge with `model import`, persisted
    manifests, raw representation-sensitive diff, and opt-in normalized
    `.gguf` versus `safetensors` comparison. Includes
    `run_model_artifact_review.sh` for a single smokeable walkthrough.
*   **LLaMA Bridge & AI Integration (`ai-and-inference/ai-integration/`)** ⚠️
    Showcases C++ host integrations wrapping standard AI runtimes (like `llama.cpp`) inside T81's deterministic governance boundaries.
*   **T81 Genesis (`aspirational/T81Genesis.cpp`)** 🔥
    A conceptual masterclass. This C++ file sketches the bootstrap sequence of a fully autonomous, policy-governed T81 runtime environment initiating its own cognitive loops.

## 🚀 How to Run the Demos

### Prerequisites
Ensure your project is built, typically in `Release` mode to avoid timeouts on heavy tensor ops, though `Debug` is useful for tracking assertions:
```bash
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --target t81 -j4
```

Verify your environment and initialize your local CanonFS state:
```bash
./build/t81 env doctor
```

### Running `.t81` Scripts
To execute a standard T81 script via the VM:
```bash
./build/t81 code run examples/core-language/hello_world.t81
```

### Running C++ Host Integrations
Compiled C++ demos (like `T81Genesis` or `llama_runner_demo`) output binaries to your build directory. Run them directly:
```bash
./build/examples/T81Genesis
```

## 🤝 Contribution Guidelines

We welcome new examples! When adding to this directory:
1. **Maintain Determinism:** Avoid relying on system time, non-deterministic PRNGs, or un-gated network access in your `.t81` scripts.
2. **Find the Right Home:** Place your example in the appropriate subdirectory rather than the root.
3. **Include Comments:** Explain *why* the example exists. If it tests a specific Axion trap or TISC opcode, note it clearly at the top of the file.
4. **Update the Legend:** If your demo represents a new capability, tag it appropriately (✅, ⚠️, 🔥, 🧪).
