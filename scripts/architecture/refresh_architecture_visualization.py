#!/usr/bin/env python3
"""Rebuild the v4.0.0 architecture visualization datasets.

The historical 2026-11-30 snapshot under docs/architecture/visualization/history/
is the starting point. Source paths are moved to the restructured layout, line
anchors are relocated by matching source text between the two pinned commits,
and v4.0.0 components are added. Output is deterministic for the pinned commits.
"""

import argparse
import copy
import difflib
import functools
import json
import os
import re
import subprocess
import sys

OUT_DIR = "docs/architecture/visualization"
HISTORY_DIR = os.path.join(OUT_DIR, "history", "2026-11-30")
OLD = "fc1c8800b7a78cbc88171f79f9f91ecad763e9f2"
NEW = "24742f65f0d1086cea037337e4a5e4b6f55cd72b"
RELEASE = "4.0.0"
STAMP = "2026-12-29T21:41:25Z"

FILES = [
    "architecture_layers.json", "architecture_nodes.json", "architecture_edges.json",
    "architecture_interfaces.json", "architecture_gaps.json", "execution_paths.json",
    "architecture_evidence.json", "visualization_layout.json", "subsystem_summary.json",
    "coverage_manifest.json", "component_evidence_index.json", "research_programs.json",
    "pull_requests_snapshot.json",
]

MOVES = {
    "benchmarks/": "research/benchmarks/",
    "experiments/": "research/experiments/",
    "ternaryos/": "research/ternaryos/",
    "tools/": "cli/",
    **{f"{d}/": f"runtime/{d}/" for d in
       ("codec", "crypto", "drivers", "fs", "inference", "isa", "kernel", "lang", "src", "vm")},
}
PATH_OVERRIDES = {
    "lang/CMakeLists.txt": "runtime/src/lang/CMakeLists.txt",
    "docs/ai-context/BASE01_2026-11-03.md": "docs/ai-context/history/BASE01_2026-11-03.md",
    "docs/ai-context/T81_RESEARCH_STATUS_2026-11-10.md":
        "docs/ai-context/history/T81_RESEARCH_STATUS_2026-11-10.md",
}
LINE_OVERRIDES = {("src/core/CMakeLists.txt", 46): 46}

CLI = "sub.layer.1_lang.cli"
MCP = "sub.layer.1_lang.mcp_control_plane"
SDK = "sub.layer.1_lang.python_sdk"
RECEIPT_CLI = "mod.cli.receipt_commands"
VM = "sub.layer.2_exec.t81vm"
ISA = "sub.layer.2_exec.tisc_isa"
DUALRAIL = "mod.vm.dualrail"
REGIME = "sub.layer.2_exec.regime_dispatch"
AXION = "sub.layer.4_services.axion_kernel"
CANONFS = "sub.layer.4_services.canonfs"
ED25519 = "sub.layer.4_services.ed25519_receipts"
PROVIDER = "sub.layer.4_services.provider_governance"
HORIZON_D = "sub.layer.5_os.horizon_d_plane2"
CONTRACTS = "sub.layer.7_assurance.substrate_contracts"
KIT = "sub.layer.7_assurance.substrate_kit"
COMMONS = "sub.layer.7_assurance.research_commons"
CI = "sub.layer.7_assurance.ci_governance"
HYPS = "sub.layer.7_assurance.hypothesis_register"

MCP_SRC = "cli/cli/core/mcp_server.cpp"
MAIN_SRC = "cli/cli/core/main.cpp"
RECEIPT_SRC = "cli/cli/core/cmd_receipt.cpp"
ED_SRC = "runtime/src/crypto/ed25519_bundle.cpp"
GOV_SRC = "runtime/src/provider/provider_governor.cpp"
PYBIND_SRC = "runtime/lang/python/t81_python.cpp"
CLIENT_SRC = "sdk/python/t81/mcp_client.py"
TENSOR_SRC = "runtime/vm/tensor_helpers.cpp"
KIT_DIR = "research/experiments/ternary_substrate_kit"
BLUEPRINT = "docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md"


def git(*args):
    return subprocess.check_output(["git", *args])


@functools.lru_cache(None)
def tree(commit):
    return frozenset(p for p in git("ls-tree", "-r", "-t", "-z", "--name-only", commit).decode().split("\0") if p)


@functools.lru_cache(None)
def lines(commit, path):
    return git("show", f"{commit}:{path}").decode("utf-8", "replace").splitlines()


def moved(path):
    if path in PATH_OVERRIDES:
        return PATH_OVERRIDES[path]
    for old, new in MOVES.items():
        if path.startswith(old):
            return new + path[len(old):]
    return path


def remap(path):
    target = moved(path)
    if target.rstrip("/") not in tree(NEW):
        raise SystemExit(f"Unmapped path: {path} -> {target}")
    return target


@functools.lru_cache(None)
def line_map(path):
    a = [l.strip() for l in lines(OLD, path)]
    b = [l.strip() for l in lines(NEW, remap(path))]
    out = {}
    for i, j, n in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(n):
            out[i + k + 1] = j + k + 1
    return out


def relocate(path, line):
    if (path, line) in LINE_OVERRIDES:
        return LINE_OVERRIDES[(path, line)]
    mapping = line_map(path)
    if line in mapping:
        return mapping[line]
    text = lines(OLD, path)[line - 1].strip()
    hits = [i + 1 for i, l in enumerate(lines(NEW, remap(path))) if l.strip() == text]
    if len(hits) == 1:
        return hits[0]
    raise SystemExit(f"Cannot relocate {path}:{line}")


def anchor(path, needle, start=1):
    for i, l in enumerate(lines(NEW, path), 1):
        if i >= start and needle in l:
            return i
    raise SystemExit(f"Anchor not found: {path}: {needle}")


PROSE_PATH = re.compile(r"(?<![A-Za-z0-9_/.-])((?:%s)[A-Za-z0-9_./*-]*)" %
                        "|".join(re.escape(k) for k in MOVES))


def prose(text):
    def sub(m):
        token = m.group(1)
        trail = ""
        while token.endswith("."):
            token, trail = token[:-1], "." + trail
        return moved(token) + trail
    return PROSE_PATH.sub(sub, text)


def relocate_ref(ref):
    m = re.match(r"^([^:\s]+):(\d+)(.*)$", ref)
    if not m:
        return prose(ref)
    path, line, rest = m.group(1), int(m.group(2)), m.group(3)
    return f"{remap(path)}:{relocate(path, line)}{rest}"


def stamp(data, key="baseline_commit", time_key="generated_at"):
    data[key] = NEW
    data["release"] = RELEASE
    data[time_key] = STAMP
    data["derived_from"] = {"snapshot": HISTORY_DIR.replace(os.sep, "/"), "synchronized_commit": OLD}
    head = [k for k in ("schema_version", key, "release", time_key, "derived_from") if k in data]
    return {**{k: data[k] for k in head}, **{k: v for k, v in data.items() if k not in head}}


def node(nid, name, layer, sources, interfaces, description, production, *, parent=None,
         status="PRODUCTION_CORE", coverage="DEDICATED_SUITE", compiled=True, execution="HOSTED",
         qualification="UNVERIFIED", qual_evidence=None):
    return {
        "id": nid, "name": name, "layer_id": layer,
        "category": "module" if parent else "subsystem", "parent_id": parent,
        "maturity": {
            "source_presence": True, "compilation": compiled, "execution": execution,
            "test_coverage": coverage, "qualification": qualification, "production_status": status,
        },
        "source_paths": sources, "public_interfaces": interfaces, "description": description,
        "maturity_evidence": {
            "compilation_evidence": "CMake target / build system verification" if compiled
            else "Not compiled (Python tooling or documentation)",
            "execution_evidence": f"Demonstrated in {execution} execution profile" if execution != "NONE"
            else "Specification / charter only, no runtime execution",
            "test_evidence": f"Verified under test_coverage {coverage}" if coverage != "NONE"
            else "No dedicated automated test suite",
            "qualification_evidence": qual_evidence or
            f"Unverified for formal qualification; {name} has no continuity qualification receipt.",
            "production_evidence": production,
        },
    }


def edge(eid, src, dst, kind, path, needle, notes, ref="CALL_SITE", status="VERIFIED_IMPLEMENTED", start=1):
    return {
        "id": eid, "source_id": src, "dest_id": dst, "relationship_type": kind,
        "direction": "source_to_dest", "verification_status": status,
        "evidence": {"source_file": path, "line": anchor(path, needle, start), "notes": notes,
                     "reference_type": ref},
        "derivation_method": "MANUALLY_CURATED",
    }


def pathway(pid, name, steps, entry, exit_, classification="VERIFIED_IMPLEMENTED", unresolved="None"):
    out = []
    for i, (module, path, needle, action, ref) in enumerate(steps, 1):
        out.append({"step_number": i, "module": module, "file": path, "line": anchor(path, needle),
                    "action": action, "observation_status": "STATICALLY_SUPPORTED", "reference_type": ref})
    return {
        "id": pid, "name": name, "classification": classification, "tracing_method": "STATICALLY_TRACED",
        "entry_point": f"{out[0]['file']}:{out[0]['line']} ({entry})",
        "exit_point": f"{out[-1]['file']}:{out[-1]['line']} ({exit_})",
        "steps": out, "unresolved_transitions": unresolved,
    }


def phase(pid, title, disposition, receipt, pr, details):
    return {"phase_id": pid, "title": title, "disposition": disposition, "receipt": receipt,
            "pr": pr, "details": details}


def build_layers(d):
    desc = {
        "layer.1_lang": "T81Lang parsing, AST construction, semantic analysis, IR generation, the t81 CLI, "
                        "the native MCP control plane, the Python SDK, and opt-in toolchain bridges.",
        "layer.2_exec": "Frozen TISC v1.9.0 instruction contract, bytecode decoding, the T81VM deterministic "
                        "interpreter, Dual-Rail TMatMul, regime dispatch, and the JIT/trace cache.",
        "layer.4_services": "Axion governance kernel, CanonFS content-addressed storage, Ed25519 receipt "
                            "sealing, provider governance, codecs, and hashing.",
        "layer.5_os": "Experimental TernaryOS guest kernel and enclave, HAL, page allocation MMU, the DAIOS "
                      "(RFC-00D2) target architecture, and the planned DEC-004 Horizon D Plane 2.",
        "layer.7_assurance": "Hypothesis register H01–H08, SCG continuity receipts, v4.0.0 substrate contracts, "
                             "the substrate conformance kit, the Research Commons, regression suites, and CI gates.",
    }
    for layer in d["layers"]:
        layer["description"] = desc.get(layer["id"], layer["description"])
    return stamp(d)


def build_nodes(d):
    nodes = d["nodes"]
    for n in nodes:
        n["source_paths"] = [remap(p) for p in n["source_paths"]]
        n["description"] = prose(n["description"])
        n["maturity_evidence"] = {k: prose(v) for k, v in n["maturity_evidence"].items()}
    by = {n["id"]: n for n in nodes}

    by[CLI]["description"] = ("Unified entry point for compilation, VM execution, CanonFS operations, weight "
                              "import, MCP serving, receipt inspection, hook evaluation, and the experimental "
                              "enclave runner.")
    by["sub.layer.1_lang.toolchain_bridges"]["description"] = (
        "Opt-in translation bridges mapping TISC bytecode into LLVM IR and MLIR dialect representations; "
        "off by default.")
    by[ISA]["description"] = ("Frozen TISC v1.9.0 specification with 209 opcodes (0–173 frozen core) covering "
                              "balanced-ternary arithmetic, AI tensor opcodes, and Axion governance primitives.")
    by[ISA]["source_paths"] += ["spec/tisc-spec.md", "spec/rfcs/RFC-00D6-versioned-tisc-state-transition-contract.md"]
    by[VM]["description"] = ("Interpreter executing TISC programs with multi-context scheduling, fault injection, "
                             "Axion policy checks before side effects, and the Dual-Rail TMatMul fast path.")
    by[VM]["source_paths"] += ["runtime/vm/vm_support.cpp", "spec/t81vm-spec.md"]
    by["mod.vm.interpreter_core"]["description"] = (
        "Primary switch statement dispatching the 209 TISC opcodes, updating program counter, registers, and memory.")
    by[AXION]["description"] = ("Mandatory policy arbiter enforcing ethics constraints Theta-1..9, loop bound "
                                "limits, memory quotas, tensor hash allowlists, and immutable axion_root.apl policy.")
    by[CANONFS]["description"] = ("Content-addressed immutable storage keyed by CanonHash81 (objects/h1-<hash>.blk), "
                                  "with the accepted RFC-00D1 v1 JSON interchange contract.")
    by[CANONFS]["source_paths"].append("spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md")
    by["sub.layer.4_services.crypto"]["public_interfaces"] = ["t81::crypto::sha3_512()", "t81::CanonHash81"]
    by["sub.layer.5_os.ternaryos_kernel"]["description"] = (
        "Experimental hardware abstraction layer, interrupt handlers, and kernel services booting on QEMU "
        "AArch64 and x86_64, plus the headless t81 enclave run path. Outside the deterministic-core guarantees.")
    by["sub.layer.5_os.ternaryos_kernel"]["source_paths"].append(
        "docs/research/proposals/TERNARYOS_BOOT_TO_RECEIPT_CONTRACT_v0.1.md")
    cpp_count = sum(1 for p in tree(NEW) if p.startswith("tests/cpp/") and p.endswith(".cpp"))
    suite = by["sub.layer.7_assurance.cpp_test_suite"]
    suite["description"] = (f"{cpp_count} C++ test sources under tests/cpp/ executing fail-closed validation "
                            "under both Debug and Release (-DNDEBUG) modes.")
    suite["maturity_evidence"]["qualification_evidence"] = (
        f"Test harness infrastructure ({cpp_count} C++ test sources); acts as verifier, not qualified subject.")
    suite["public_interfaces"] = ["t81_t81int_test" if i == "t81_int_test" else i for i in suite["public_interfaces"]]
    by[CI]["source_paths"].append("scripts/ci/check_agent_synthesis_gate.py")

    new = [
        node(MCP, "Native C++ MCP Control Plane", "layer.1_lang",
             [MCP_SRC, "cli/cli/core/mcp_server.hpp", "cli/cli/core/mcp_internal/mcp_policy_eval.cpp",
              "cli/cli/core/mcp_internal/mcp_io_jail.cpp", "cli/cli/core/mcp_internal/mcp_tisc_subgraph.cpp",
              "spec/rfcs/RFC-00D8-mcp-compact-envelope.md"],
             ["t81::cli::run_mcp_serve()", "t81::cli::run_hook_eval_command()", "t81 mcp serve", "t81 hook eval"],
             "17-tool stdio JSON-RPC MCP server with RFC-00D8 compact framing, policy preflight, transactional "
             "tx_begin/tx_commit/tx_abort, subgraph execution, and the t81 hook eval PreToolUse bridge.",
             "Compiled into t81_tool_cli and linked by the t81 executable; Governed non-DCP surface."),
        node(RECEIPT_CLI, "Receipt CLI Commands", "layer.1_lang",
             [RECEIPT_SRC, "cli/cli/core/cmd_receipt_elevation.cpp",
              "spec/rfcs/RFC-00D9-receipt-backed-capability-elevation.md"],
             ["run_receipt_command()", "t81 receipt inspect", "t81 receipt verify-packet"],
             "Offline receipt inspection, diffing, approval, rejection, export, packet verification, and "
             "RFC-00D9 capability elevation checks.",
             "Dispatched from cli/cli/core/main.cpp as the receipt subcommand of the t81 executable.", parent=CLI),
        node(SDK, "Python SDK (t81==4.0.0)", "layer.1_lang",
             ["sdk/python/t81/__init__.py", CLIENT_SRC, "sdk/python/t81/advisory.py",
              "sdk/python/t81/eval_compare.py", "sdk/python/t81/base81_resolver.py",
              "sdk/python/t81/crypto_agility.py", "sdk/python/t81/federated_handoff.py", PYBIND_SRC,
              "pyproject.toml"],
             ["t81.McpClient", "t81.AdvisoryProposer", "t81.eval_compare", "t81.base81_resolver",
              "t81.crypto_agility", "t81.federated_handoff", "t81._t81"],
             "Python package for CPython 3.9–3.14 combining the native _t81 pybind11 bindings with pure-Python "
             "MCP, advisory, evaluation, resolver, crypto-agility, and federated handoff modules.",
             "Packaged by pyproject.toml as t81==4.0.0; _t81 is built by pybind11_add_module in CMakeLists.txt."),
        node(DUALRAIL, "Dual-Rail TMatMul & SBDR1T2D Cache", "layer.2_exec",
             [TENSOR_SRC, "runtime/vm/internal/vm_tensor_adt_opcodes.inc", "runtime/src/vm/dualrail_telemetry.hpp"],
             ["t81::vm::internal::tensor_matmul_checked_cached()", "t81::vm::internal::dualrail_telemetry()"],
             "Dual-Rail (P, N) ternary matrix multiplication fast path with SBDR1T2D weight caching and "
             "process-wide fallback telemetry.",
             "Compiled into t81_vm; telemetry is staged under runtime/src/vm/ outside PUBLIC_API_LOCK.json.",
             parent=VM),
        node(REGIME, "Regime Dispatch Selector (R0–R4)", "layer.2_exec",
             ["runtime/src/vm/regime_dispatch.cpp", "runtime/src/vm/regime_dispatch.hpp"],
             ["t81::vm::RegimeSelector"],
             "Deterministic multi-batch regime selector for kernel choice and worker counts. Staged as a "
             "standalone library used by tests, examples, and benchmarks.",
             "Built as the standalone t81_regime_dispatch library; not linked by t81_vm or the t81 CLI.",
             status="EXPERIMENTAL_FRONTIER"),
        node(ED25519, "Ed25519 Receipt Sealing & DAG Verification", "layer.4_services",
             [ED_SRC, "runtime/src/crypto/ed25519_bundle.hpp", "spec/rfcs/RFC-00D4-accountable-decision-bundle.md"],
             ["t81::crypto::sign_rfc00d4_payload_b64()", "t81::crypto::verify_rfc00d4_payload_b64()",
              "t81::crypto::verify_dag()"],
             "Native C++23 Ed25519 signing and verification for RFC-00D4 accountable decision bundles and "
             "receipt DAG verification.",
             "Built as t81_crypto in runtime/src/crypto/CMakeLists.txt and linked by t81_tool_cli and _t81."),
        node(PROVIDER, "Provider Governance (ProviderGovernor & DpeMcpCoordinator)", "layer.4_services",
             [GOV_SRC, "runtime/src/provider/provider_governor.hpp", "runtime/src/provider/t81_vm_provider.cpp",
              "runtime/src/provider/dpe_mcp_coordinator.cpp",
              "docs/research/proposals/PROVIDER_EXECUTION_CONTRACT_v0.1.md"],
             ["t81::provider::ProviderGovernor::execute()", "t81::provider::DpeMcpCoordinator",
              "t81.provider.evidence.v1"],
             "Runs provider requests under Axion policy and records t81.provider.evidence.v1. "
             "DpeMcpCoordinator is unit-tested and is not on the MCP server call path.",
             "Built as t81_provider and t81_provider_adapters; governed by a draft execution contract.",
             status="EXPERIMENTAL_FRONTIER"),
        node(HORIZON_D, "DEC-004 Horizon D Plane 2 (Planned)", "layer.5_os",
             [BLUEPRINT, "docs/ai-context/DECISIONS_AND_GOVERNANCE.md"], [],
             "Planned / Design Target for advisory neural OS helpers with a < 100 MB RSS cap on 8 GB M2 hosts. "
             "Not implemented; holds no direct write or commit authority.",
             "Design target recorded in docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md without an implementation.",
             status="DESIGN_ONLY", coverage="NONE", compiled=False, execution="NONE",
             qual_evidence="Planned design target (DEC-004); no implementation exists to qualify."),
        node(CONTRACTS, "v4.0.0 Substrate Contracts & API Lock", "layer.7_assurance",
             ["docs/governance/SUBSTRATE_CONTRACTS.json", "docs/governance/PUBLIC_API_LOCK.json",
              "docs/governance/MATURITY_CANONICAL_STATUS.json", "docs/architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md",
              "docs/architecture/DEPENDENCY_FIREWALL.md"],
             ["SUBSTRATE_CONTRACTS.json", "PUBLIC_API_LOCK.json"],
             "Machine-verifiable substrate contract manifest and public API lock at 4.0.0, with the "
             "substrate/ecosystem boundary and dependency firewall guidance.",
             "Checked by t81_substrate_contracts_test and the repository governance gates.",
             status="GOVERNANCE_AND_ASSURANCE", compiled=False,
             qual_evidence="Governance / research assurance artifact; not a qualified software subsystem."),
        node(KIT, "Ternary Substrate Conformance Kit (v0.1.0)", "layer.7_assurance",
             [f"{KIT_DIR}/README.md", f"{KIT_DIR}/corpus.v1.json", f"{KIT_DIR}/oracle.py",
              f"{KIT_DIR}/trit_machine.py", f"{KIT_DIR}/cpp/substrate_kit_runner.cpp"],
             ["t81.substrate-kit-result.v1", "t81_substrate_kit_runner"],
             "Experimental correctness-only corpus of 4388 balanced-ternary vectors with an independent trit "
             "model and a C++ runner. Says nothing about speed, energy, or hardware advantage.",
             "Registered under tests/CMakeLists.txt as an experimental research instrument.",
             status="RESEARCH_PROTOTYPE", qualification="EXPLORATORY",
             qual_evidence="Self-authored correctness corpus; not independently qualified."),
        node(COMMONS, "Research Commons", "layer.7_assurance",
             ["cli/research_commons/commons.py", "docs/research/commons/manifest.v1.json",
              "docs/research/commons/README.md"],
             ["cli/research_commons/commons.py", "manifest.v1.json"],
             "Offline, read-only discovery CLI over a versioned manifest that pins research evidence by "
             "commit, path, and hash.",
             "Exercised by tests/research_commons/test_commons.py in the research-commons workflow.",
             status="GOVERNANCE_AND_ASSURANCE", compiled=False,
             qual_evidence="Governance / research assurance artifact; not a qualified software subsystem."),
    ]
    nodes.extend(new)
    order = {l: i for i, l in enumerate(dict.fromkeys(n["layer_id"] for n in nodes))}
    nodes.sort(key=lambda n: order[n["layer_id"]])
    d["total_nodes"] = len(nodes)
    return stamp(d)


def build_edges(d):
    edges = d["edges"]
    for e in edges:
        ev = e["evidence"]
        ev["line"] = relocate(ev["source_file"], ev["line"])
        ev["source_file"] = remap(ev["source_file"])
        ev["notes"] = prose(ev["notes"])
    edges += [
        edge("edge.contain.sub.cli_to_mod.receipt_commands", CLI, RECEIPT_CLI, "containment", MAIN_SRC,
             "return run_receipt_command(args);", "CLI dispatches the receipt subcommand to run_receipt_command()."),
        edge("edge.contain.sub.t81vm_to_mod.dualrail", VM, DUALRAIL, "containment", TENSOR_SRC,
             "bool try_dualrail_ternary_matmul_2d(", "T81VM contains the Dual-Rail matmul fast path.",
             "FUNCTION_DEFINITION"),
        edge("edge.dep.cli_to_mcp_invoke", CLI, MCP, "function_invocation", MAIN_SRC,
             "return t81::cli::run_mcp_serve(", "t81 mcp serve enters the native MCP server."),
        edge("edge.dep.mcp_to_axion_invoke", MCP, AXION, "function_invocation", MCP_SRC,
             "auto res = t81::axion::parse_policy(content);", "MCP policy tools parse Axion .apl policy."),
        edge("edge.dep.mcp_to_vm_invoke", MCP, VM, "function_invocation", MCP_SRC,
             "auto vm = t81::vm::make_interpreter_vm(", "MCP transaction and subgraph tools run TISC programs on T81VM."),
        edge("edge.dep.mcp_to_dualrail_dataflow", MCP, DUALRAIL, "runtime_data_flow", MCP_SRC,
             "const auto dr_tel = t81::vm::internal::dualrail_telemetry();",
             "MCP reads Dual-Rail telemetry after VM execution."),
        edge("edge.dep.mcp_to_ed25519_invoke", MCP, ED25519, "function_invocation", MCP_SRC,
             "t81::crypto::sign_rfc00d4_payload_b64(session_kp.seed", "MCP signs RFC-00D4 receipt payloads."),
        edge("edge.dep.mcp_to_canonfs_dataflow", MCP, CANONFS, "runtime_data_flow", MCP_SRC,
             "auto wres = drv->write_object(", "MCP persists receipts as CanonFS objects."),
        edge("edge.dep.receipt_cli_to_ed25519_invoke", RECEIPT_CLI, ED25519, "function_invocation", RECEIPT_SRC,
             "rec.ed25519_verified = t81::crypto::verify_rfc00d4_payload_b64(",
             "Receipt inspection verifies Ed25519 signatures."),
        edge("edge.dep.sdk_to_mcp_dataflow", SDK, MCP, "runtime_data_flow", CLIENT_SRC,
             "self._proc = subprocess.Popen(", "McpClient launches t81 mcp serve and exchanges JSON-RPC over stdio."),
        edge("edge.dep.sdk_to_vm_invoke", SDK, VM, "function_invocation", PYBIND_SRC,
             'm.def("make_interpreter_vm"', "The _t81 bindings expose T81VM construction to Python."),
        edge("edge.dep.sdk_to_provider_invoke", SDK, PROVIDER, "function_invocation", PYBIND_SRC,
             "auto outcome = governor.execute(", "The _t81 bindings forward ProviderGovernor execution."),
        edge("edge.dep.sdk_to_ed25519_link", SDK, ED25519, "link_dependency", "CMakeLists.txt",
             "target_link_libraries(_t81 PRIVATE", "_t81 links t81_crypto.", "DECLARATION"),
        edge("edge.dep.provider_to_axion_invoke", PROVIDER, AXION, "function_invocation", GOV_SRC,
             "outcome.authorization_verdict = policy_engine_->evaluate(ctx);",
             "ProviderGovernor evaluates Axion policy before provider execution."),
        edge("edge.dep.provider_to_canonfs_dataflow", PROVIDER, CANONFS, "runtime_data_flow", GOV_SRC,
             "auto write_res = canonfs_driver_->write_object(", "ProviderGovernor writes evidence to CanonFS."),
        edge("edge.dep.provider_to_vm_invoke", PROVIDER, VM, "function_invocation",
             "runtime/src/provider/t81_vm_provider.cpp", "auto vm = t81::vm::make_interpreter_vm(",
             "The T81VM provider adapter executes requests on the interpreter."),
        edge("edge.dep.provider_to_ed25519_invoke", PROVIDER, ED25519, "function_invocation",
             "runtime/src/provider/dpe_mcp_coordinator.cpp", "t81::crypto::sign_rfc00d4_payload_b64(",
             "DpeMcpCoordinator signs RFC-00D4 payloads."),
        edge("edge.dep.interpreter_to_dualrail_invoke", "mod.vm.interpreter_core", DUALRAIL, "function_invocation",
             "runtime/vm/internal/vm_tensor_adt_opcodes.inc", "t81::vm::internal::tensor_matmul_checked_cached(",
             "The TMatMul opcode calls the cached matmul entry that tries the Dual-Rail fast path."),
        edge("edge.dep.dualrail_to_tensors_invoke", DUALRAIL, "sub.layer.3_num.ternary_tensors",
             "function_invocation", TENSOR_SRC, "return t81::ops::matmul(lhs, rhs);",
             "Dual-Rail falls back to the reference tensor matmul.", start=2200),
        edge("edge.dep.regime_to_hypotheses_evidence", REGIME, HYPS, "research_or_evidence_relationship",
             "runtime/src/vm/regime_dispatch.hpp", "H06-MEM-04 deterministic multi-batch regime dispatch selector.",
             "RegimeSelector originates from the H06-MEM-04 regime dispatch work.", "COMMENT"),
        edge("edge.dep.horizon_d_to_mcp_intent", HORIZON_D, MCP, "architectural_design_relationship", BLUEPRINT,
             "| **Plane 2** |", "Planned Plane 2 helpers are advisory and have no direct commit authority.",
             "DESCRIPTIVE_FILE", "PROPOSED_INTEGRATION"),
        edge("edge.dep.kit_to_bigint_test", KIT, "sub.layer.3_num.multi_precision_bigint", "test_coverage",
             f"{KIT_DIR}/cpp/substrate_kit_runner.cpp", 'if (r.op == "add") res = a + T81BigInt',
             "The substrate kit runner checks T81BigInt against the corpus."),
        edge("edge.dep.kit_to_int_test", KIT, "sub.layer.3_num.fixed_width_integers", "test_coverage",
             f"{KIT_DIR}/cpp/substrate_kit_runner.cpp", "T81Int<",
             "The substrate kit runner checks T81Int fixed-width arithmetic.", "CALL_SITE", start=30),
        edge("edge.dep.commons_to_hypotheses_evidence", COMMONS, HYPS, "research_or_evidence_relationship",
             "docs/research/commons/manifest.v1.json", '"path": "docs/research/continuity/HYPOTHESIS_REGISTER_v1.json"',
             "The Research Commons manifest pins the hypothesis register.", "DESCRIPTIVE_FILE"),
        edge("edge.dep.contracts_to_sdk_evidence", CONTRACTS, SDK, "research_or_evidence_relationship",
             "docs/architecture/OVERVIEW.md", "| Python SDK |",
             "SUBSTRATE_CONTRACTS.json is the primary contract for the Python SDK.", "DESCRIPTIVE_FILE"),
        edge("edge.dep.contracts_to_isa_evidence", CONTRACTS, ISA, "research_or_evidence_relationship",
             "docs/architecture/OVERVIEW.md", "| TISC ISA |",
             "TISC v1.9.0 is recorded as the frozen ISA contract.", "DESCRIPTIVE_FILE"),
    ]
    d["total_edges"] = len(edges)
    return stamp(d)


def build_interfaces(d):
    fixes = {
        "iface.frontend.ir_generator": "tests/cpp/frontend_ir_generator_test.cpp",
        "iface.vm.step": "tests/cpp/vm_decoder_test.cpp",
        "iface.axion.evaluate": "tests/cpp/axion_policy_conformance_matrix_test.cpp",
        "iface.canonfs.write_object": "tests/cpp/canonfs_persistent_driver_test.cpp",
    }
    for i in d["interfaces"]:
        i["test_evidence"] = fixes.get(i["id"], i["test_evidence"])
        if i["id"] == "iface.canonfs.write_object":
            i["contract"] = "Stores payload under an immutable CanonHash81 digest with a portable hex filename (objects/h1-<hash>.blk)."
            i["outputs"] = "Result<CanonRef> containing the content hash"
            i["consumer_node_ids"] += [MCP, PROVIDER]
        if i["id"] == "iface.axion.evaluate":
            i["consumer_node_ids"].append(PROVIDER)

    def iface(iid, name, prov, cons, entry, contract, inp, out, err, det, test):
        return {"id": iid, "name": name, "provider_node_id": prov, "consumer_node_ids": cons,
                "entry_point": entry, "contract": contract, "inputs": inp, "outputs": out,
                "error_handling": err, "determinism_requirements": det, "test_evidence": test}

    d["interfaces"] += [
        iface("iface.mcp.serve", "t81 mcp serve", MCP, [CLI, SDK],
              "t81::cli::run_mcp_serve(const std::vector<std::string>&, ...)",
              "Serves the 17 native MCP tools over stdio JSON-RPC 2.0 with RFC-00D8 compact framing.",
              "JSON-RPC requests and tool arguments", "JSON-RPC responses with structured tool results",
              "Returns JSON-RPC errors or fail-closed tool results with error codes",
              "Policy evaluation and receipt payloads use canonical encodings",
              "tests/python/test_mcp_client.py"),
        iface("iface.crypto.sign_rfc00d4", "sign_rfc00d4_payload_b64", ED25519, [MCP, PROVIDER],
              "t81::crypto::sign_rfc00d4_payload_b64(seed, public_key, canonical_payload)",
              "Signs a canonical RFC-00D4 payload with Ed25519.",
              "32-byte seed, 32-byte public key, canonical payload", "Base64 Ed25519 signature",
              "Callers verify the signature and fail closed on mismatch",
              "Ed25519 signatures are deterministic for a fixed key and payload",
              "tests/cpp/ed25519_bundle_test.cpp"),
        iface("iface.provider.execute", "ProviderGovernor::execute", PROVIDER, [SDK],
              "t81::provider::ProviderGovernor::execute(IAiProvider&, const ProviderRequest&, const ExecutionContext&, ...)",
              "Authorizes a provider request through Axion and records t81.provider.evidence.v1.",
              "Provider, request, and execution context", "GovernedExecutionOutcome",
              "Denies execution when policy is missing or denies the request",
              "Deterministic providers must report zero Dual-Rail fallbacks",
              "tests/cpp/provider_contract_test.cpp"),
        iface("iface.sdk.mcp_client", "McpClient.call", SDK, [SDK],
              "t81.McpClient.call(name, arguments=None, ...)",
              "Invokes one MCP tool on a t81 mcp serve subprocess.",
              "Tool name and argument mapping", "Decoded tool result",
              "Raises McpRpcError on protocol or subprocess failure",
              "Inherits the determinism of the invoked MCP tool",
              "tests/python/test_mcp_client.py"),
    ]
    d["total_interfaces"] = len(d["interfaces"])
    return stamp(d)


def build_gaps(d):
    for g in d["gaps"]:
        ev = g["evidence"]
        ev["line"] = relocate(ev["source_file"], ev["line"])
        ev["source_file"] = remap(ev["source_file"])
        g["description"] = prose(g["description"])

    def gap(gid, name, cls, layer, desc, path, needle, notes, q):
        return {"id": gid, "name": name, "gap_classification": cls, "affected_layer": layer,
                "description": desc, "evidence": {"source_file": path, "line": anchor(path, needle), "notes": notes},
                "unresolved_questions": q}

    d["gaps"] += [
        gap("gap.horizon_d_plane2", "DEC-004 Horizon D Plane 2 Neural Helpers", "PROPOSED_INTEGRATION",
            "layer.5_os", "Plane 2 stochastic and neural subsystems are a Planned / Design Target and are not implemented.",
            BLUEPRINT, "| **Plane 2** |", "Plane 2 is marked Planned / Design Target with zero direct commit authority.",
            "Which advisory helpers can meet the < 100 MB RSS cap and the promotion gate?"),
        gap("gap.dpe_coordinator_integration", "DpeMcpCoordinator on the MCP Call Path", "PARTIAL_INTEGRATION",
            "layer.4_services", "DpeMcpCoordinator is unit-tested but is not called by the native MCP server.",
            "docs/architecture/layers/mcp-control-plane.md", "is not on the MCP server call path",
            "The MCP control-plane layer document records that the coordinator is off the server call path.",
            "Should the MCP transaction tools be routed through DpeMcpCoordinator?"),
        gap("gap.bigint_str_sign_magnitude", "T81BigInt::str() Sign-Magnitude Rendering", "VERIFIED_GAP",
            "layer.3_num", "Frozen T81BigInt::str() renders some negative results in sign-magnitude form. "
            "runtime/src/core/canonical_bigint_str.hpp provides canonical rendering.",
            f"{KIT_DIR}/discrepancies/bigint_str_sign_magnitude.json", '"id": "DISC-SUBSTRATE-KIT-001',
            "Research Commons discrepancy record surfaced by the substrate conformance kit.",
            "Changing T81BigInt::str() waits for a governed major API version bump."),
        gap("gap.ci04_portability", "CI-04 Windows and ARM64 Portability Lanes", "PARTIAL_INTEGRATION",
            "layer.7_assurance", "CI-04 remains open until Windows and Linux/ARM64 CI run clean on main.",
            "docs/status/HARDENING_BACKLOG.md", "- CI-04:", "CI-04 is re-targeted to 2027-01-31.",
            "How many consecutive clean nightly runs are needed to close CI-04?"),
    ]
    d["total_gaps"] = len(d["gaps"])
    return stamp(d)


def build_paths(d):
    for p in d["paths"]:
        p["entry_point"] = relocate_ref(p["entry_point"])
        p["exit_point"] = relocate_ref(p["exit_point"])
        for s in p["steps"]:
            s["line"] = relocate(s["file"], s["line"])
            s["file"] = remap(s["file"])
            s["action"] = prose(s["action"])
        tr = p.get("runtime_trace_evidence")
        if tr:
            tr["observation_scope"] = re.sub(
                r"vm\.cpp:(\d+)", lambda m: f"runtime/vm/vm.cpp:{relocate('vm/vm.cpp', int(m.group(1)))}",
                tr["observation_scope"])
    d["paths"] += [
        pathway("path.10_sdk_mcp_subgraph", "Python SDK to MCP Subgraph Execution and Receipt", [
            (SDK, CLIENT_SRC, "self._proc = subprocess.Popen(", "McpClient starts the t81 mcp serve subprocess", "CALL_SITE"),
            (CLI, MAIN_SRC, "return t81::cli::run_mcp_serve(", "CLI enters the native MCP server", "CALL_SITE"),
            (MCP, MCP_SRC, 'name == "t81.run_subgraph"', "MCP routes the t81.run_subgraph tool call", "DISPATCH_SITE"),
            (VM, MCP_SRC, "auto vm = t81::vm::make_interpreter_vm(std::make_unique", "MCP constructs a policy-bound T81VM", "CALL_SITE"),
            (DUALRAIL, MCP_SRC, "const auto dr_tel = t81::vm::internal::dualrail_telemetry();", "MCP reads Dual-Rail telemetry", "CALL_SITE"),
            (ED25519, MCP_SRC, "t81::crypto::sign_rfc00d4_payload_b64(session_kp.seed", "Receipt payload is signed with Ed25519", "CALL_SITE"),
            (CANONFS, MCP_SRC, "auto wres = drv->write_object(", "Signed receipt is stored in CanonFS", "CALL_SITE"),
        ], "McpClient", "Driver::write_object"),
        pathway("path.11_dualrail_tmatmul", "Dual-Rail TMatMul Fast Path", [
            ("mod.vm.interpreter_core", "runtime/vm/internal/vm_tensor_adt_opcodes.inc", "case t81::tisc::Opcode::TMatMul:",
             "Interpreter handles the TMatMul opcode", "DISPATCH_SITE"),
            (DUALRAIL, TENSOR_SRC, "if (try_dualrail_ternary_matmul_2d(lhs, rhs, rhs_canon_hash, fast_out))",
             "Cached matmul tries the Dual-Rail fast path", "CALL_SITE"),
            ("sub.layer.3_num.ternary_tensors", TENSOR_SRC, "return t81::ops::matmul(lhs, rhs);",
             "Fallback uses the reference tensor matmul", "CALL_SITE"),
        ], "TMatMul", "t81::ops::matmul"),
        pathway("path.12_provider_governance", "Governed Provider Execution", [
            (SDK, PYBIND_SRC, "auto outcome = governor.execute(", "Python binding calls ProviderGovernor::execute", "CALL_SITE"),
            (PROVIDER, GOV_SRC, "GovernedExecutionOutcome ProviderGovernor::execute(", "ProviderGovernor begins governed execution", "FUNCTION_DEFINITION"),
            (AXION, GOV_SRC, "outcome.authorization_verdict = policy_engine_->evaluate(ctx);", "Axion evaluates the request", "CALL_SITE"),
            (VM, "runtime/src/provider/t81_vm_provider.cpp", "auto vm = t81::vm::make_interpreter_vm(", "T81VM provider adapter runs the request", "CALL_SITE"),
        ], "ProviderGovernor.execute", "make_interpreter_vm", classification="EXPERIMENTAL",
            unresolved="Provider execution contract is a draft."),
        pathway("path.13_receipt_verification", "Offline Receipt Verification", [
            (CLI, MAIN_SRC, "return run_receipt_command(args);", "CLI routes the receipt subcommand", "CALL_SITE"),
            (RECEIPT_CLI, RECEIPT_SRC, "int run_receipt_command(const Args& args)", "Receipt command handler parses arguments", "FUNCTION_DEFINITION"),
            (ED25519, ED_SRC, "bool verify_rfc00d4_payload_b64(", "Ed25519 signature is verified", "FUNCTION_DEFINITION"),
        ], "t81 receipt", "verify_rfc00d4_payload_b64"),
    ]
    # Point the telemetry step at the run_subgraph handler.
    p10 = d["paths"][-4]
    p10["steps"][4]["line"] = anchor(MCP_SRC, "const auto dr_tel = t81::vm::internal::dualrail_telemetry();",
                                     p10["steps"][3]["line"])
    p11 = d["paths"][-3]
    p11["steps"][2]["line"] = anchor(TENSOR_SRC, "return t81::ops::matmul(lhs, rhs);", p11["steps"][1]["line"])
    p11["exit_point"] = f"{TENSOR_SRC}:{p11['steps'][2]['line']} (t81::ops::matmul)"
    d["total_paths"] = len(d["paths"])
    return stamp(d)


def build_evidence(d):
    for r in d["authoritative_references"]:
        if r["id"] == "ref.tisc_opcode_registry":
            r["description"] = "Normative register of the 209 TISC v1.9.0 opcodes, with 0–173 as the frozen core."
    for rid, path, desc in [
        ("ref.architecture_overview", "docs/architecture/OVERVIEW.md", "Current architecture overview by layer and plane."),
        ("ref.substrate_contracts", "docs/governance/SUBSTRATE_CONTRACTS.json", "Machine-verifiable v4.0.0 substrate contracts."),
        ("ref.public_api_lock", "docs/governance/PUBLIC_API_LOCK.json", "Locked public API surface at 4.0.0."),
        ("ref.substrate_boundary", "docs/architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md", "v4.0.0 substrate and ecosystem boundary."),
        ("ref.rfc00d1", "spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md", "Accepted CanonFS v1 JSON interchange contract."),
        ("ref.rfc00d4", "spec/rfcs/RFC-00D4-accountable-decision-bundle.md", "Accepted accountable decision bundle contract."),
        ("ref.rfc00d6", "spec/rfcs/RFC-00D6-versioned-tisc-state-transition-contract.md", "Accepted versioned TISC state transition contract."),
        ("ref.rfc00d8", "spec/rfcs/RFC-00D8-mcp-compact-envelope.md", "Accepted MCP compact envelope contract."),
        ("ref.rfc00d9", "spec/rfcs/RFC-00D9-receipt-backed-capability-elevation.md", "Accepted receipt-backed capability elevation contract."),
        ("ref.rfc00e1", "spec/rfcs/RFC-00E1-balanced-ternary-multi-precision-arithmetic-contract.md", "Accepted SCG-08 multi-precision arithmetic evaluation contract."),
        ("ref.dec004_blueprint", BLUEPRINT, "DEC-004 stratified AI OS blueprint; Horizon D is planned only."),
        ("ref.current_state", "docs/ai-context/CURRENT_STATE.json", "Dated operational status index and active holds."),
    ]:
        d["authoritative_references"].append({"id": rid, "path": path, "description": desc})
    d["unresolved_architectural_questions"] += [
        "UQ-04: Integration of DpeMcpCoordinator and RegimeSelector into the default MCP and VM call paths.",
        "UQ-05: Canonical rendering of T81BigInt::str() in a future governed major API version.",
    ]
    return stamp(d, time_key="verification_timestamp")


def build_layout(d, layers, nodes):
    colors = {l["id"]: l["color_theme"] for l in layers}
    elev = {l["id"]: l["y_level"] for l in layers}
    positions = {}
    for lid in elev:
        members = [n["id"] for n in nodes if n["layer_id"] == lid]
        cols = 4 if len(members) <= 12 else 5
        rows = (len(members) + cols - 1) // cols
        for i, nid in enumerate(members):
            r, c = divmod(i, cols)
            x = round(-375 + c * 750 / (cols - 1))
            z = 0 if rows == 1 else round(-150 + r * 300 / (rows - 1))
            positions[nid] = {"x": x, "y": elev[lid], "z": z, "color": colors[lid], "cluster": lid}
    d["rendering_engine"] = "HTML5 Canvas 2D isometric projection"
    d["layer_elevations"] = elev
    d["node_positions"] = positions
    return stamp(d)


def build_summary(d, nodes, edges):
    subs = [n for n in nodes if n["category"] == "subsystem"]
    ids = {n["id"] for n in subs}
    seen, out = set(), []
    for e in edges:
        key = (e["source_id"], e["dest_id"], e["relationship_type"])
        if e["source_id"] in ids and e["dest_id"] in ids and key not in seen:
            seen.add(key)
            out.append({"source": key[0], "target": key[1], "relationship_type": key[2],
                        "verification_status": e["verification_status"]})
    d["subsystems"] = [{"id": n["id"], "name": n["name"], "layer_id": n["layer_id"],
                        "maturity": copy.deepcopy(n["maturity"])} for n in subs]
    d["summary_edges"] = out
    d["subsystem_count"] = len(subs)
    d["edge_count"] = len(out)
    return stamp(d)


def build_coverage(d, nodes, edges, ifaces, paths):
    tops = git("ls-tree", "-d", "--name-only", NEW).decode().split()
    mapped = {}
    for n in nodes:
        for p in n["source_paths"]:
            top = p.split("/")[0]
            if top in tops:
                mapped.setdefault(top, [])
                if n["id"] not in mapped[top]:
                    mapped[top].append(n["id"])
    reasons = {
        ".devcontainer": "Development container configuration.",
        ".t81": "Local T81 workspace metadata.",
        "archive": "Archived historical records.",
        "cmake": "Shared CMake build helpers.",
        "examples": "Example programs and research demonstrations.",
        "third_party": "Vendored third-party dependencies.",
    }
    unmapped = {t: reasons.get(t, f"Directory {t}/ is not modeled as a standalone node.") for t in tops if t not in mapped}
    d["repository_directories"] = {
        "total_top_level_directories": len(tops), "mapped_count": len(mapped), "unmapped_count": len(unmapped),
        "mapped": {t: ", ".join(mapped[t]) for t in sorted(mapped)}, "unmapped": unmapped,
    }
    d["coverage_metrics"] = {
        "total_nodes_defined": len(nodes), "total_edges_defined": len(edges),
        "total_interfaces_defined": len(ifaces), "total_execution_pathways_defined": len(paths),
        "top_level_directory_representation_percentage": round(100 * len(mapped) / len(tops), 2),
    }
    return stamp(d)


@functools.lru_cache(None)
def cmake_targets():
    """Map test source files to the CMake targets that build or run them."""
    found = {}
    for cm in sorted(p for p in tree(NEW) if p.endswith("CMakeLists.txt")):
        text = "\n".join(lines(NEW, cm))
        base = os.path.dirname(cm)
        for m in re.finditer(r"add_(?:executable|test)\(\s*(?:NAME\s+)?([A-Za-z0-9_]+)\s+([^)]*)\)", text):
            name, body = m.group(1), m.group(2)
            for src in re.findall(r"([A-Za-z0-9_./${}-]+\.(?:cpp|py))", body):
                src = re.sub(r"\$\{(CMAKE_SOURCE_DIR|PROJECT_SOURCE_DIR|CMAKE_CURRENT_SOURCE_DIR)\}/",
                             lambda k: (base + "/" if k.group(1) == "CMAKE_CURRENT_SOURCE_DIR" and base else ""), src)
                if src not in tree(NEW) and base and f"{base}/{src}" in tree(NEW):
                    src = f"{base}/{src}"
                if src in tree(NEW):
                    found.setdefault(src, [])
                    if name not in found[src]:
                        found[src].append(name)
    return found


def build_index(d, nodes):
    by = {n["id"]: n for n in nodes}
    comps = d["components"]
    for c in comps:
        c["test_files"] = [remap(p) for p in c["test_files"]]
        c["receipt_files"] = [remap(p) for p in c["receipt_files"]]
        c["name"] = by[c["component_id"]]["name"]
    cby = {c["component_id"]: c for c in comps}
    cby[CLI]["test_files"] = ["tests/cpp/cli_check_test.cpp", "tests/cpp/cli_contract_test.cpp"]
    cby["mod.frontend.ir_generator"]["test_files"] = ["tests/cpp/frontend_ir_generator_test.cpp"]
    cby[ISA]["test_files"].append("tests/cpp/vm_state_transition_conformance_matrix_test.cpp")
    cby[CI].update(test_files=["tests/ci/check_root_structure_test.py", "tests/ci/check_architecture_coherence_test.py",
                               "tests/ci/test_status_anchor_sync.py"],
                   evidence_notes="Statically supported by root-structure, architecture-coherence, and status-anchor CI tests.")
    cby["sub.layer.7_assurance.cpp_test_suite"].update(
        test_files=["tests/ci/test_stable_baseline_compliance.py"],
        evidence_notes="Statically supported by the stable-baseline compliance checker test.")
    cby[HYPS].update(test_files=["research/benchmarks/h07_wasmtime_opa/run_h07_benchmark.py",
                                 "tests/ci/test_arch003_external_watch.py"],
                     evidence_notes="Statically supported by the H07 smoke test and the ARCH-003 external-watch test.")
    cby["sub.layer.7_assurance.scg_continuity"].update(
        test_files=["research/experiments/scg08_arithmetic_work/test_exp_scg08_01.cpp",
                    "tests/ci/check_rfc_lifecycle_hygiene_test.py"],
        evidence_notes="Statically supported by the SCG-08 Gate 1 harness and RFC lifecycle hygiene test.")

    def comp(nid, rel, tests, notes, receipts=()):
        n = by[nid]
        return {"component_id": nid, "name": n["name"], "layer_id": n["layer_id"],
                "relationship_classification": rel, "test_files": list(tests), "cmake_test_targets": [],
                "receipt_files": list(receipts), "evidence_notes": notes}

    S = "STATICALLY_SUPPORTED"
    comps += [
        comp(MCP, S, ["tests/python/test_mcp_client.py", "tests/cpp/mcp_jsonrpc_fuzz_smoke_test.cpp",
                      "tests/ci/test_mcp_tx_commit_prog_pin_and_sbdr_mount.py",
                      "tests/ci/test_mcp_airlock_hardening_and_inspector.py"],
             "Statically supported by MCP client, fuzz-smoke, transaction, and airlock tests."),
        comp(RECEIPT_CLI, S, ["tests/ci/test_kev_and_receipt_bundle.py", "tests/python/test_verify_packet_cli.py",
                              "tests/python/test_rfc00d9_capability_elevation.py"],
             "Statically supported by receipt bundle, verify-packet, and capability elevation tests."),
        comp(SDK, S, ["tests/python/test_mcp_client.py", "tests/python/test_advisory_proposer.py",
                      "tests/python/test_base81_resolver.py", "tests/python/test_federated_handoff.py",
                      "tests/python/test_bindings.py", "tests/python/test_installed_sdk.py"],
             "Statically supported by SDK module tests; binding and installed-wheel tests run in the python-wheels workflow."),
        comp(DUALRAIL, S, ["tests/cpp/dualrail_sbdr_vm_test.cpp"], "Statically supported by the Dual-Rail SBDR VM test."),
        comp(REGIME, S, ["tests/vm/test_regime_dispatch.cpp"], "Statically supported by the regime dispatch unit test."),
        comp(ED25519, S, ["tests/cpp/ed25519_bundle_test.cpp"], "Statically supported by the Ed25519 bundle test."),
        comp(PROVIDER, S, ["tests/cpp/provider_contract_test.cpp", "tests/cpp/dpe_mcp_unification_test.cpp",
                           "tests/ci/test_provider_schema_conformance.py"],
             "Statically supported by provider contract, schema conformance, and DPE coordinator tests."),
        comp(HORIZON_D, "NOT_MAPPED", [], "Planned DEC-004 design target with no implementation or tests."),
        comp(CONTRACTS, S, ["tests/python/test_substrate_contracts.py"],
             "Statically supported by the substrate contracts test."),
        comp(KIT, S, [f"{KIT_DIR}/test_substrate_kit.py", f"{KIT_DIR}/cpp/substrate_kit_runner.cpp"],
             "Statically supported by the kit's drift, independence, schema, and mutation tests."),
        comp(COMMONS, S, ["tests/research_commons/test_commons.py"],
             "Statically supported by the Research Commons tests in the research-commons workflow."),
    ]
    targets = cmake_targets()
    for c in comps:
        found = []
        for t in c["test_files"]:
            for name in targets.get(t, []):
                if name not in found:
                    found.append(name)
        c["cmake_test_targets"] = found
    comps.sort(key=lambda c: c["component_id"])
    d["total_components"] = len(comps)
    d["classification_summary"] = {k: sum(c["relationship_classification"] == k for c in comps)
                                   for k in ("VERIFIED", "STATICALLY_SUPPORTED", "UNVERIFIED", "NOT_MAPPED")}
    return stamp(d)


def build_research(d):
    progs = {p["id"]: p for p in d["programs"]}
    phases = {ph["phase_id"]: ph for p in d["programs"] for ph in p["phases"]}
    for ph in phases.values():
        ph["receipt"] = remap(ph["receipt"])

    phases["SCG-08_P1"].update(
        title="Gate 1: Signed-Domain Arithmetic Work Harness",
        disposition="GATE1_ACCEPTED", receipt="research/experiments/scg08_arithmetic_work/GATE1_IMPLEMENTATION_REPORT.md",
        pr="Accepted by maintainer 2026-12-02",
        details="Gate 1 implementation accepted following the t81_exp_scg08_01 harness checks; RFC-00E1 records the evaluation contract.")
    progs["program.scg"]["phases"] += [
        phase("SCG-08_G2A", "Gate 2 Option A: Arithmetic Work Campaign", "CLOSED",
              "archive/records/audits/2026-12-02-scg08-gate2-option-a/GATE2_OPTION_A_RESULTS.md", "Completed 2026-12-02",
              "Tier 1 H02a supported; Tier 2 software-limb comparison falsified. Software limb counts do not falsify physical 3-state silicon."),
        phase("SCG-08_G2B", "Gate 2 Option B", "AUTHORIZATION_WITHHELD", "docs/BUILDABLE_NEXT_STEPS.md", "None",
              "Campaign Option B remains unauthorized."),
    ]
    progs["program.scg"]["status"] = "CLOSED_OPTION_A_OPTION_B_WITHHELD"

    phases["TISC-1.1.0"].update(
        phase_id="TISC-1.9.0", title="TISC v1.9.0 Freeze Integrity",
        details="Enforces the 209-opcode TISC v1.9.0 registry with 0–173 as the frozen core.")
    phases["CPA-004"]["pr"] = "#709 (closed unmerged)"
    phases["T81-ISA-002"].update(
        disposition="ACCEPTED_RFC", pr="Accepted RFC-00D6",
        details="RFC-00D6 is accepted as Governed non-DCP and preserves the frozen TISC v1.9.0 core 0–173 and the historical tisc-cpa-v1.0 profile.")
    progs["program.tisc_t81vm"]["lead_subsystems"] += [DUALRAIL, REGIME]
    progs["program.tisc_t81vm"]["phases"].append(phase(
        "DUALRAIL", "Dual-Rail TMatMul and SBDR1T2D Caching", "IMPLEMENTED_TESTED",
        "docs/architecture/layers/vm.md", "Merged baseline",
        "Dual-Rail fast path with fallback telemetry, covered by t81_dualrail_sbdr_vm_test."))

    phases["T81-SIA-001"]["pr"] = "#701 and #705 merged; #702 and #703 closed unmerged"
    phases["PR-748"].update(disposition="CLOSED_UNMERGED", pr="#748 (closed unmerged)",
                            details="Stacked CanonFS block metadata authorization change was closed without merging.")
    progs["program.canonfs_storage"]["lead_subsystems"].append(ED25519)
    progs["program.canonfs_storage"]["phases"] += [
        phase("RFC-00D1", "CanonFS Foreign Filesystem Interchange", "ACCEPTED_RFC",
              "spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md", "Accepted 2026-12-06",
              "v1 JSON interchange contract accepted; archive/bundle export, symlink interchange, and live-sync remain out of scope."),
        phase("RFC-00D4", "Accountable Decision Bundle", "ACCEPTED_RFC",
              "spec/rfcs/RFC-00D4-accountable-decision-bundle.md", "Accepted RFC",
              "Ed25519-sealed receipts verified by t81_ed25519_bundle_test and t81_provider_contract_test."),
        phase("RFC-00D4-PQC", "Cryptographic Agility Addendum", "DRAFT_RFC",
              "docs/research/proposals/RFC-00D4-PQC-crypto-agility-addendum.md", "Draft proposal",
              "Additive crypto-agility proposal; existing Ed25519 v1 bundles are preserved."),
    ]

    phases["BASE-01"].update(pr="#698 and #699 closed unmerged",
                             details="Reference performance baseline inquiry. Physical host qualification remains unavailable.")
    phases["RTL-DOTPROD"].update(receipt="research/experiments/ternary_hardware_feasibility/design_c_ht1_ternary.v",
                                 pr="Tracked in research/experiments/ternary_hardware_feasibility/")

    d["programs"] += [
        {"id": "program.v4_substrate", "name": "v4.0.0 Substrate, MCP Airlock & Python SDK",
         "domain": "Language and Development", "lead_subsystems": [MCP, SDK, RECEIPT_CLI, PROVIDER, CONTRACTS],
         "status": "RELEASED_4_0_0",
         "summary": "Substrate and ecosystem separation with locked contracts, the native MCP airlock, and the Python SDK.",
         "phases": [
             phase("RFC-00D8", "MCP Compact Envelope", "ACCEPTED_RFC", "spec/rfcs/RFC-00D8-mcp-compact-envelope.md",
                   "Accepted 2026-12-08", "Compact framing across the 17 native MCP tools."),
             phase("RFC-00D9", "Receipt-Backed Capability Elevation", "ACCEPTED_RFC",
                   "spec/rfcs/RFC-00D9-receipt-backed-capability-elevation.md", "Accepted 2026-12-08",
                   "Capability elevation verified by t81_rfc00d9_capability_elevation_test."),
             phase("V4.0.0", "Substrate / Ecosystem Separation Release", "RELEASED",
                   "docs/architecture/SUBSTRATE_ECOSYSTEM_BOUNDARY.md", "#980 (d9d27885)",
                   "PUBLIC_API_LOCK.json and SUBSTRATE_CONTRACTS.json at 4.0.0; PyPI serves t81==4.0.0."),
             phase("SUBSTRATE-KIT", "Ternary Substrate Conformance Kit v0.1.0", "EXPERIMENTAL_CORRECTNESS_CORPUS",
                   f"{KIT_DIR}/README.md", "#993",
                   "4388-vector correctness corpus. Surfaced the T81BigInt::str() sign-magnitude discrepancy. No performance or hardware-advantage claim."),
         ]},
        {"id": "program.active_holds", "name": "Active Research Holds", "domain": "Research and Assurance",
         "lead_subsystems": [HYPS, HORIZON_D], "status": "HOLDS_INTACT",
         "summary": "Research lanes that remain stopped, blocked, archived, or unauthorized.",
         "phases": [
             phase("F01-HOST-BOLQ-v1", "F01 BOLQ Migration", "STOP",
                   "docs/research/proposals/RFC-00D7-F01-BOLQ-MIGRATION/REVIEW_PLAN.md", "None",
                   "Not adopted; M1–M6 remain STOP."),
             phase("H01-10A", "H01 / Investigation 10A Physical Storage", "BLOCKED",
                   "docs/research/INVESTIGATION_10A_PHYSICAL_STORAGE_EVIDENCE_ASSESSMENT.md", "None",
                   "Physical evaluation is blocked pending external device evidence."),
             phase("AXION-AI-001", "AXION-AI-001", "ARCHIVED_INACTIVE",
                   "docs/research/proposals/AXION-AI-001-HD01/MEMORANDUM.md", "None",
                   "Archived and inactive; authority model not adopted."),
             phase("T81-AIOPT-001-M2", "T81-AIOPT-001 M2", "EXECUTION_BLOCKED",
                   "archive/records/audits/2026-11-29-hold-reevaluation/AIOPT_M2_DISPOSITION.md", "None",
                   "M2 execution remains blocked."),
             phase("DEC-004", "Horizon D Plane 2", "PLANNED_DESIGN_TARGET", BLUEPRINT, "None",
                   "Planned advisory neural helpers; not implemented."),
             phase("H05-R01", "H05 Abstention-Cost Protocol", "AUTHORIZATION_WITHHELD",
                   "docs/research/proposals/H05_ABSTENTION_COST_PROTOCOL_v0.1.md", "None",
                   "Draft protocol; execution is not authorized."),
             phase("ARCH-003", "ARCH-003 Host Clock Enforcement", "HOST_CLOCK_ENFORCEMENT_BLOCKED",
                   "docs/research/continuity/evidence/arch003_external_watch.json", "None",
                   "Observation-only external watch; no experiments authorized."),
         ]},
    ]

    hyps = {h["hypothesis_id"]: h for h in d["hypothesis_mappings"]}
    for h in hyps.values():
        for s in h["linked_studies"]:
            if s["study_id"] == "SCG-08":
                s["scope"] = ("Gate 1 accepted; Gate 2 Option A closed (Tier 1 H02a supported, Tier 2 software "
                              "limbs falsified). Option B remains unauthorized.")
    hyps["H02"]["linked_studies"].append({
        "study_id": "SUBSTRATE-KIT", "scope": "Self-authored 4388-vector correctness corpus; recorded the "
                                              "T81BigInt::str() sign-magnitude discrepancy."})
    hyps["H05"]["linked_studies"].append({
        "study_id": "H05-R01", "scope": "Draft abstention-cost protocol; execution is not authorized."})
    return stamp(d, key="authoritative_baseline_commit")


PRS = [
    (995, 'fix(ci): reduce runner pressure and smoke-test packaged artifacts', 'OPEN', '24742f65f0d1086cea037337e4a5e4b6f55cd72b', '80aab7072f6a6f72d9b040c81b5238f5d98485bf', None,
     [CI, SDK], "IN_PROGRESS", "OPEN — Reduces CI runner pressure and adds packaged-artifact smoke tests."),
    (994, 'chore(deps): bump softprops/action-gh-release from 3.0.5 to 3.1.1', 'OPEN', '24742f65f0d1086cea037337e4a5e4b6f55cd72b', 'd4eead154efe725599edfe7fe7dd9c99d6475cc7', None,
     [CI], "NOT_RECORDED", "OPEN — Dependabot GitHub Actions update."),
    (993, 'fix(ci): harden CI, add the substrate conformance kit, and refresh the repository for v4.0.0', 'MERGED', 'cc82b445a79205521954dd8f4c029f7ceedb53dc', 'd9e32c6376790fdd6eb5b82c1e9302b49b9c208a', '24742f65f0d1086cea037337e4a5e4b6f55cd72b',
     [CI, KIT, CONTRACTS], "PASSED", "MERGED — CI hardening, substrate conformance kit, and v4.0.0 repository refresh."),
    (990, 'chore(deps): bump peter-evans/create-pull-request from 8.1.3 to 8.1.5', 'OPEN', '24742f65f0d1086cea037337e4a5e4b6f55cd72b', 'e1a3219d5b2da2036bb8f35f4582f7be16d603c7', None,
     [CI], "NOT_RECORDED", "OPEN — Dependabot GitHub Actions update."),
    (988, 'Fix Reproducibility Ledger Axion trace capture after validator move', 'MERGED', 'b0b3f54765f88c66361f2904af100eb05d9ee4bf', '95ecfaee69761bb0a76311cfc34390cb4f39cff9', 'cc82b445a79205521954dd8f4c029f7ceedb53dc',
     [CI, AXION], "PASSED", "MERGED — Repairs Axion trace capture paths."),
    (987, 'chore(deps): bump the codeql-action group across 1 directory with 3 updates', 'OPEN', '24742f65f0d1086cea037337e4a5e4b6f55cd72b', '49045094a87e058980bcf6df4e0439c25114c1f7', None,
     [CI], "NOT_RECORDED", "OPEN — Dependabot GitHub Actions update."),
    (985, 'fix(cli): spin findings, model intake custody, external consumer path', 'MERGED', 'b9dfa53e4267f2065fa1cc67863791f37d86c39e', '9c3c6eff81b3767484e3a9d9afb89f5aef613590', '2c1f5f9d5a1f141117ce1a9cbd7904c0edd4c36a',
     [CLI, "mod.cli.weights_tool"], "PASSED", "MERGED — CLI fixes and model intake custody."),
    (984, 'docs: refresh LCARS index.html for v4.0.0 substrate release', 'MERGED', 'd9d27885988415a1765b0f986bcd4b68d6a6aeb2', 'efacae2be67c0ff61d08dbb5175b9bd78e962cb3', '7e1c436801af3c8b8633c7f16f73762f858b152e',
     [CONTRACTS], "PASSED", "MERGED — Documentation refresh of the root index page."),
    (983, 'feat(sdk): discrete math, Plane 2 scaffold, agent golden loop', 'OPEN', 'cc82b445a79205521954dd8f4c029f7ceedb53dc', 'a7c79a89bdd9cfee2cb9e1acef9607905316fb7a', None,
     [SDK, HORIZON_D], "NOT_RECORDED", "OPEN — Needs review against the v4.0.0 substrate boundary and DEC-004."),
    (981, 'docs: refresh ai-context and architecture for v4.0.0 on main', 'MERGED', '7b3686c90cd1a2fee84b38a43aab217cc389022c', 'fafdc682124f79492c896e6fe6204fe50f69cd7f', 'a9d7b9fce6b04445219ee3f96cb5a59c385cea0e',
     [CONTRACTS], "PASSED", "MERGED — v4.0.0 context and architecture documentation refresh."),
    (980, 'chore(release): v4.0.0 Substrate / Ecosystem Separation bump, contract locks, status refresh & notes', 'MERGED', '8cc9cc539601e60738caf2233e736792b7b601bb', 'c4531d83e3cbf00b0472a5f865829da3edb7e87b', 'd9d27885988415a1765b0f986bcd4b68d6a6aeb2',
     [CONTRACTS, SDK], "PASSED", "MERGED — v4.0.0 release."),
    (979, 'feat(v4.0.0): native C++ t81 receipt verify-packet CLI and substrate/ecosystem boundary guide', 'MERGED', '7f7296445fd706628235585a465c249fda051cc0', '8f5895843d93e8a1e396effaf8cb1ccda6fd1e5a', '8cc9cc539601e60738caf2233e736792b7b601bb',
     [RECEIPT_CLI, CONTRACTS], "PASSED", "MERGED — Adds t81 receipt verify-packet."),
    (978, 'chore(release): v3.3.0 bump, DEC-004 reference packet, external-consumer-template & contract lock', 'MERGED', '76b223ea1f0c6b66e2cee44ebd393701290dd11e', '4cd0186c480cb9e0fedc49a89e0910836d0fcc47', '7f7296445fd706628235585a465c249fda051cc0',
     [CONTRACTS], "PASSED", "MERGED — v3.3.0 release."),
    (977, 'feat(v3.3.0): machine-verifiable SUBSTRATE_CONTRACTS.json manifest, top-level crypto_agility exports & airlock kit v3.2.0', 'MERGED', '5f7f1dee76dd017b85c083272573351e0b5c7427', '82754b8dab5dfd3bd49b7ab619b7f4010249d7a1', '76b223ea1f0c6b66e2cee44ebd393701290dd11e',
     [CONTRACTS, SDK, MCP], "PASSED", "MERGED — Introduces SUBSTRATE_CONTRACTS.json."),
    (974, 'feat(v3.3.0): DEC-004 pluggable local advisor adapters & SHA3-512 evidence packet emitter', 'MERGED', 'aa4bdb05319bc569deb84ec1a8a94c1851fb63f1', 'df9810fa1bf93ce75478d9fffa950b79da52e04c', '9580eb1c6e01591752ffbfa9f18b3c53166dd48f',
     [SDK], "PASSED", "MERGED — Advisory adapter and evidence packet support."),
    (973, 'feat(v3.2.0): RFC-00D4-PQC Phase C axion_root.apl crypto-epoch floor & verify-envelope CLI', 'MERGED', 'b487e0098deb88a6dc4450a1fef60468e6b86877', '7de000ffacb7819a429ff92b68cc48ab1c52cbd6', 'aa4bdb05319bc569deb84ec1a8a94c1851fb63f1',
     [RECEIPT_CLI, AXION], "PASSED", "MERGED — Crypto-epoch floor and envelope verification."),
]


def build_prs(d):
    prs = [{"pr_number": n, "title": t, "state": s, "base_sha": b, "head_sha": h, "merge_commit": m,
            "affected_subsystems": subs, "checks_status": chk, "review_disposition": disp}
           for n, t, s, b, h, m, subs, chk, disp in PRS]
    states = {}
    for p in prs:
        states[p["state"]] = states.get(p["state"], 0) + 1
    d["provenance"] = "GitHub pull request API observed at the snapshot timestamp"
    d["pr_inventory_summary"] = {"total_open_prs_observed": states.get("OPEN", 0), "cataloged_prs": len(prs),
                                 "state_breakdown": states}
    d["pull_requests"] = prs
    return stamp(d, key="authoritative_baseline_commit", time_key="snapshot_timestamp")


def build():
    src = {}
    for f in FILES:
        with open(os.path.join(HISTORY_DIR, f), encoding="utf-8") as fh:
            src[f] = json.load(fh)
    out = {}
    out["architecture_layers.json"] = build_layers(src["architecture_layers.json"])
    out["architecture_nodes.json"] = build_nodes(src["architecture_nodes.json"])
    out["architecture_edges.json"] = build_edges(src["architecture_edges.json"])
    out["architecture_interfaces.json"] = build_interfaces(src["architecture_interfaces.json"])
    out["architecture_gaps.json"] = build_gaps(src["architecture_gaps.json"])
    out["execution_paths.json"] = build_paths(src["execution_paths.json"])
    out["architecture_evidence.json"] = build_evidence(src["architecture_evidence.json"])
    layers = out["architecture_layers.json"]["layers"]
    nodes = out["architecture_nodes.json"]["nodes"]
    edges = out["architecture_edges.json"]["edges"]
    out["visualization_layout.json"] = build_layout(src["visualization_layout.json"], layers, nodes)
    out["subsystem_summary.json"] = build_summary(src["subsystem_summary.json"], nodes, edges)
    out["coverage_manifest.json"] = build_coverage(
        src["coverage_manifest.json"], nodes, edges, out["architecture_interfaces.json"]["interfaces"],
        out["execution_paths.json"]["paths"])
    out["component_evidence_index.json"] = build_index(src["component_evidence_index.json"], nodes)
    out["research_programs.json"] = build_research(src["research_programs.json"])
    out["pull_requests_snapshot.json"] = build_prs(src["pull_requests_snapshot.json"])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", default=OUT_DIR)
    ap.add_argument("--check", action="store_true", help="Fail if the committed datasets differ")
    args = ap.parse_args()
    stale = []
    for name, data in build().items():
        text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        path = os.path.join(args.out_dir, name)
        if args.check:
            with open(path, encoding="utf-8") as fh:
                if fh.read() != text:
                    stale.append(name)
            continue
        os.makedirs(args.out_dir, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    if stale:
        sys.exit("Stale datasets: " + ", ".join(stale))
    print("Architecture visualization datasets are current." if args.check else f"Wrote {len(FILES)} datasets to {args.out_dir}")


if __name__ == "__main__":
    main()
