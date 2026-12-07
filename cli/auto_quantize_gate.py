#!/usr/bin/env python3
"""Sprint 2: Autonomous Ternarization, Quality/Perplexity & MCP Airlock Gate.

Quantizes FP32/checkpoint tensors via BitNet absmean into SBDR1T2D + CanonFS,
computes FP32-vs-ternary perplexity/accuracy metrics, compiles & verifies the
TISC forward graph via ``sdk/python/t81/tisc_codegen.py``, and commits
(``trit = +1``) inside ``t81 mcp serve`` (``isolated=True``,
``auto_abort_on_deny=True``) ONLY if both quality and policy invariants pass.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import random
import struct
import sys
import tempfile
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "tools"))

from ffi.python.t81.tisc_codegen import (  # noqa: E402
    McpToolSession,
    TiscGraphCompiler,
    TiscGraphSpec,
    default_t81_bin,
    sha3_512_hex,
)
import pack_ternary_model as packer  # noqa: E402


def _f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def generate_fp32_calibration_checkpoint(
    *,
    d_model: int = 128,
    d_ff: int = 256,
    vocab_size: int = 64,
    seq_len: int = 4,
    num_layers: int = 2,
    sparsity: float = 0.75,
    noise_std: float = 0.002,
    seed: int = 1337,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Create a realistic FP32 BitNet checkpoint with continuous Gaussian noise around {-1,0,+1}."""
    base_tensors, cfg = packer.generate_synthetic_bitnet_weights(
        d_model=d_model,
        d_ff=d_ff,
        vocab_size=vocab_size,
        seq_len=seq_len,
        num_layers=num_layers,
        sparsity=sparsity,
        seed=seed,
    )
    rng = random.Random(seed + 99)
    fp32_tensors: dict[str, dict[str, Any]] = {}
    for name, entry in base_tensors.items():
        shape = list(entry["shape"])
        vals = list(entry["values"])
        if name in {"model.norm_unit.weight", "model.zero_canvas"}:
            fp32_tensors[name] = {"shape": shape, "dtype": "F32", "values": [float(v) for v in vals]}
            continue
        noisy: list[float] = []
        for v in vals:
            if v == 0.0:
                noisy.append(rng.gauss(0.0, noise_std * 0.5))
            else:
                noisy.append(float(v) * (0.995 + 0.01 * rng.random()) + rng.gauss(0.0, noise_std))
        fp32_tensors[name] = {"shape": shape, "dtype": "F32", "values": noisy}
    cfg["source"] = "synthetic_fp32_calibration_bitnet"
    return fp32_tensors, cfg


def _rmsnorm(x: list[list[float]], w: list[float], eps: float = 1e-6) -> list[list[float]]:
    out = []
    wf = [_f32(v) for v in w]
    for row in x:
        rf = [_f32(v) for v in row]
        ss = _f32(0.0)
        for v in rf:
            ss = _f32(ss + _f32(v * v))
        inv = _f32(1.0 / math.sqrt(_f32(_f32(ss / _f32(len(rf))) + _f32(eps))))
        out.append([_f32(_f32(v * inv) * wi) for v, wi in zip(rf, wf)])
    return out


def _tquant(x: list[list[float]], thr: float = 0.5) -> list[list[float]]:
    return [
        [1.0 if _f32(v) > thr else (-1.0 if _f32(v) < -thr else 0.0) for v in row]
        for row in x
    ]


def _matmul(a: list[list[float]], b_mat: list[list[float]]) -> list[list[float]]:
    m, k, n = len(a), len(a[0]), len(b_mat[0])
    out = []
    for i in range(m):
        row = []
        for j in range(n):
            acc = 0.0
            for t in range(k):
                av = a[i][t]
                bv = b_mat[t][j]
                if av != 0.0 and bv != 0.0:
                    acc += av * bv
            row.append(_f32(acc))
        out.append(row)
    return out


def _rope(x: list[list[float]], pos: int = 0) -> list[list[float]]:
    hd = len(x[0])
    cos_t = [_f32(math.cos(float(pos) / (10000.0 ** (float(j) / float(hd))))) for j in range(0, hd, 2)]
    sin_t = [_f32(math.sin(float(pos) / (10000.0 ** (float(j) / float(hd))))) for j in range(0, hd, 2)]
    out = []
    for row in x:
        r = list(row)
        for j in range(0, hd, 2):
            v0, v1 = _f32(r[j]), _f32(r[j + 1])
            fc, fs = cos_t[j // 2], sin_t[j // 2]
            r[j] = _f32(_f32(v0 * fc) - _f32(v1 * fs))
            r[j + 1] = _f32(_f32(v0 * fs) + _f32(v1 * fc))
        out.append(r)
    return out


def _tattn(q: list[list[float]], k: list[list[float]], v: list[list[float]]) -> list[list[float]]:
    qq = _tquant(q, 0.5)
    kk = _tquant(k, 0.5)
    sq, hq, sk, hv = len(qq), len(qq[0]), len(kk), len(v[0])
    kt = [[kk[s][h] for s in range(sk)] for h in range(hq)]
    scores = _matmul(qq, kt)
    scale = _f32(1.0 / math.sqrt(float(hq)))
    probs: list[list[float]] = []
    for i in range(sq):
        sc = [_f32(scores[i][j] * scale) for j in range(sk)]
        mx = max(sc)
        ex = [_f32(math.exp(_f32(s - mx))) for s in sc]
        sm = _f32(sum(ex))
        probs.append([_f32(e / sm) for e in ex])
    out = [[0.0] * hv for _ in range(sq)]
    for i in range(sq):
        for p in range(sk):
            al = probs[i][p]
            if al == 0.0:
                continue
            for j in range(hv):
                out[i][j] = _f32(out[i][j] + _f32(al * _f32(v[p][j])))
    return out


def _silu(x: list[list[float]]) -> list[list[float]]:
    return [[_f32(_f32(v) / _f32(1.0 + _f32(math.exp(_f32(-v))))) for v in row] for row in x]


def forward_pass_from_tensor_map(
    tensor_map: dict[str, dict[str, Any]],
    cfg: dict[str, Any],
    prompt_tokens: list[int],
    *,
    quantize_activations: bool = True,
) -> tuple[int, list[float]]:
    num_layers = int(cfg["num_layers"])

    def mat(name: str) -> list[list[float]]:
        entry = tensor_map[name]
        shp, vals = entry["shape"], entry["values"]
        rows, cols = int(shp[0]), int(shp[1])
        return [[float(vals[r * cols + c]) for c in range(cols)] for r in range(rows)]

    rms_w = mat("model.norm_unit.weight")[0]
    w_emb = mat("model.embed_tokens.weight")
    x = [list(w_emb[tok]) for tok in prompt_tokens]

    for li in range(num_layers):
        p = f"model.layers.{li}"
        xn = _rmsnorm(x, rms_w)
        xq = _tquant(xn, 0.5) if quantize_activations else xn
        q = _matmul(xq, mat(f"{p}.self_attn.q_proj.weight"))
        k = _matmul(xq, mat(f"{p}.self_attn.k_proj.weight"))
        v = _matmul(xq, mat(f"{p}.self_attn.v_proj.weight"))
        q = _rope(q, 0)
        k = _rope(k, 0)
        if quantize_activations:
            v = _tquant(v, 0.5)
        attn = _tattn(q, k, v)
        attn_q = _tquant(attn, 0.5) if quantize_activations else attn
        o_out = _matmul(attn_q, mat(f"{p}.self_attn.o_proj.weight"))
        x = [[_f32(a + b) for a, b in zip(rx, ro)] for rx, ro in zip(x, o_out)]

        xn2 = _rmsnorm(x, rms_w)
        xq2 = _tquant(xn2, 0.5) if quantize_activations else xn2
        gate = _matmul(xq2, mat(f"{p}.mlp.gate_proj.weight"))
        up = _matmul(xq2, mat(f"{p}.mlp.up_proj.weight"))
        prod = [[_f32(g * u) for g, u in zip(rg, ru)] for rg, ru in zip(_silu(gate), up)]
        prod_q = _tquant(prod, 0.5) if quantize_activations else prod
        down = _matmul(prod_q, mat(f"{p}.mlp.down_proj.weight"))
        x = [[_f32(a + b) for a, b in zip(rx, rd)] for rx, rd in zip(x, down)]

    xn_f = _rmsnorm(x, rms_w)
    xq_f = _tquant(xn_f, 0.5) if quantize_activations else xn_f
    logits = _matmul(xq_f, mat("lm_head.weight"))[-1]
    best_idx = max(range(len(logits)), key=lambda idx: logits[idx])
    return best_idx, logits


def _log_softmax(logits: list[float]) -> list[float]:
    mx = max(logits)
    shifted = [v - mx for v in logits]
    lse = math.log(sum(math.exp(v) for v in shifted))
    return [v - lse for v in shifted]


def evaluate_quantization_quality(
    fp32_tensors: dict[str, dict[str, Any]],
    quantized_trits: dict[str, dict[str, Any]],
    cfg: dict[str, Any],
    prompts: list[list[int]],
    *,
    max_perplexity_ratio: float = 1.5,
    min_token_agreement: float = 1.0,
    max_zero_trit_pct: float = 99.0,
) -> dict[str, Any]:
    quant_float_map = {
        name: {"shape": list(entry["shape"]), "dtype": "F32", "values": [float(t) for t in entry["values"]]}
        for name, entry in quantized_trits.items()
    }
    fp32_nlls: list[float] = []
    tern_nlls: list[float] = []
    agreements = 0
    logit_maes: list[float] = []

    total_trits = 0
    zero_trits = 0
    for name, entry in quantized_trits.items():
        if name in {"model.norm_unit.weight", "model.zero_canvas"}:
            continue
        trits = entry["values"]
        total_trits += len(trits)
        zero_trits += sum(1 for t in trits if t == 0)

    zero_trit_pct = (100.0 * zero_trits / total_trits) if total_trits else 100.0

    for prompt in prompts:
        fp_tok, fp_logits = forward_pass_from_tensor_map(
            fp32_tensors, cfg, prompt, quantize_activations=True
        )
        tn_tok, tn_logits = forward_pass_from_tensor_map(
            quant_float_map, cfg, prompt, quantize_activations=True
        )
        # Self-consistency target: FP32 top-1 token serves as calibration label
        fp_lsm = _log_softmax(fp_logits)
        tn_lsm = _log_softmax(tn_logits)
        fp32_nlls.append(-fp_lsm[fp_tok])
        tern_nlls.append(-tn_lsm[fp_tok])
        if tn_tok == fp_tok:
            agreements += 1
        mae = sum(abs(a - b) for a, b in zip(fp_logits, tn_logits)) / len(fp_logits)
        logit_maes.append(mae)

    fp_ppl = math.exp(sum(fp32_nlls) / len(fp32_nlls))
    tn_ppl = math.exp(sum(tern_nlls) / len(tern_nlls))
    ppl_ratio = tn_ppl / max(fp_ppl, 1e-12)
    token_agreement = agreements / len(prompts)
    avg_logit_mae = sum(logit_maes) / len(logit_maes)

    passed = (
        ppl_ratio <= max_perplexity_ratio
        and token_agreement >= min_token_agreement
        and zero_trit_pct <= max_zero_trit_pct
    )
    reasons: list[str] = []
    if ppl_ratio > max_perplexity_ratio:
        reasons.append(f"perplexity_ratio {ppl_ratio:.3f} > max {max_perplexity_ratio:.3f}")
    if token_agreement < min_token_agreement:
        reasons.append(f"token_agreement {token_agreement:.3f} < min {min_token_agreement:.3f}")
    if zero_trit_pct > max_zero_trit_pct:
        reasons.append(f"zero_trit_pct {zero_trit_pct:.2f}% > max {max_zero_trit_pct:.2f}% (weight collapse)")

    return {
        "passed": passed,
        "fp32_perplexity": round(fp_ppl, 6),
        "ternary_perplexity": round(tn_ppl, 6),
        "perplexity_ratio": round(ppl_ratio, 6),
        "token_agreement": round(token_agreement, 6),
        "avg_logit_mae": round(avg_logit_mae, 6),
        "zero_trit_pct": round(zero_trit_pct, 4),
        "failure_reasons": reasons,
    }


def ternarize_checkpoint(
    tensors: dict[str, dict[str, Any]],
    threshold_factor: float = 0.5,
) -> dict[str, dict[str, Any]]:
    """Absmean {-1, 0, +1} ternarization with configurable threshold multiplier."""
    out: dict[str, dict[str, Any]] = {}
    for name, entry in tensors.items():
        shape = list(entry["shape"])
        vals = [float(v) for v in entry["values"]]
        if name == "model.norm_unit.weight":
            out[name] = {"shape": shape, "dtype": "I8", "values": [1] * len(vals)}
            continue
        if name == "model.zero_canvas":
            out[name] = {"shape": shape, "dtype": "I8", "values": [0] * len(vals)}
            continue
        trits, _ = packer.ternarize_absmean(vals, zero_threshold=threshold_factor)
        out[name] = {"shape": shape, "dtype": "I8", "values": trits}
    return out


def run_auto_quantize_gate(
    *,
    workspace_root: Path,
    fp32_tensors: dict[str, dict[str, Any]],
    cfg: dict[str, Any],
    t81_bin: Path | None = None,
    threshold_factor: float = 0.5,
    max_perplexity_ratio: float = 1.5,
    min_token_agreement: float = 1.0,
    eval_prompts: list[list[int]] | None = None,
    deny_policy_hash: bool = False,
) -> dict[str, Any]:
    """End-to-end Sprint 2 pipeline: ternarize -> quality gate -> TISC codegen -> MCP tx_commit."""
    t81 = Path(t81_bin) if t81_bin is not None else default_t81_bin()
    root = Path(workspace_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    vocab_size = int(cfg["vocab_size"])
    seq_len = int(cfg["seq_len"])
    prompts = eval_prompts or [
        [3 % vocab_size, 17 % vocab_size, 41 % vocab_size, 7 % vocab_size][:seq_len],
        [12 % vocab_size, 5 % vocab_size, 29 % vocab_size, 53 % vocab_size][:seq_len],
    ]

    # 1. Absmean ternarization -> SBDR1T2D + CanonFS
    quant_trits = ternarize_checkpoint(fp32_tensors, threshold_factor=threshold_factor)
    packed_dir = root / "packed_model"
    canon_dir = root / ".t81_canonfs"
    manifest = packer.pack_model_to_canonfs(
        tensors=quant_trits,
        out_dir=packed_dir,
        canonfs_root=canon_dir,
        t81_bin=t81,
        config=dict(cfg),
    )

    # 2. Quality & perplexity gate
    quality = evaluate_quantization_quality(
        fp32_tensors,
        quant_trits,
        cfg,
        prompts,
        max_perplexity_ratio=max_perplexity_ratio,
        min_token_agreement=min_token_agreement,
    )

    # 3. Compile & verify TISC subgraph for prompt[0]
    compiler = TiscGraphCompiler(t81_bin=t81)
    graph_spec = TiscGraphSpec.from_manifest_forward(
        manifest,
        prompts[0],
        weights_dir=packed_dir,
    )
    compile_res = compiler.compile_and_verify(
        graph_spec,
        workspace_root=root,
        canonfs_root=canon_dir,
        dry_run=True,
        verify_determinism=True,
    )

    # 4. Stage release artifact & gate inside `t81 mcp serve` (`isolated: true`, `auto_abort_on_deny: true`)
    releases_dir = root / "releases"
    backup_dir = root / "backups"
    releases_dir.mkdir(parents=True, exist_ok=True)
    target_path = releases_dir / "quantized_model_release.json"
    baseline_bytes = json.dumps({"schema": "t81.release.baseline.v1", "quantized": False}, sort_keys=True).encode("utf-8")
    if not target_path.exists():
        target_path.write_bytes(baseline_bytes)
    before_sha = f"sha3-512:{sha3_512_hex(target_path.read_bytes())}"

    # Pick primary SBDR1T2D weight shard (first 2D projection weight)
    primary_rel = manifest["tensors"]["model.layers.0.self_attn.q_proj.weight"]["shard_relpath"]
    primary_sbdr_path = packed_dir / primary_rel
    primary_sbdr_sha = f"sha3-512:{sha3_512_hex(primary_sbdr_path.read_bytes())}"

    candidate_release = {
        "schema": "t81.quantized-model-release.v1",
        "threshold_factor": threshold_factor,
        "manifest_sha3_512": manifest["manifest_sha3_512"],
        "primary_sbdr_sha3_512": primary_sbdr_sha,
        "program_sha3_512": compile_res.program_sha3_512,
        "quality": quality,
        "vm_token_output": compile_res.vm_dry_run.get("register_2"),
    }
    candidate_bytes = (json.dumps(candidate_release, indent=2, sort_keys=True) + "\n").encode("utf-8")
    candidate_sha = f"sha3-512:{sha3_512_hex(candidate_bytes)}"

    # Build immutable root Axion policy pinning release, primary SBDR shard, CanonFS hashes, and TISC bytecode
    policy_path = root / "axion_root.apl"
    allowed_hashes: list[str] = [primary_sbdr_sha]
    if not deny_policy_hash:
        allowed_hashes.append(candidate_sha)
    allowed_hashes.extend(str(entry["canon_hash"]) for entry in manifest["tensors"].values())
    quoted_hashes = " ".join(f'"{h}"' for h in sorted(set(allowed_hashes)))
    policy_text = (
        "(policy\n"
        "  (tier 6)\n"
        f"  (allowed-tensor-hashes [{quoted_hashes}])\n"
        f'  (require-axion-event (reason "require-prog-sha3-512:sha3-512:{compile_res.program_sha3_512}")))\n'
    )
    policy_path.write_text(policy_text, encoding="utf-8")

    with McpToolSession(t81, root) as mcp:
        begin_res = mcp.call_one(
            "t81.tx_begin",
            {
                "target_path": str(target_path),
                "backup_dir": str(backup_dir),
                "agent_id": "auto_quantize_gate",
                "isolated": True,
            },
        )
        if not begin_res.get("ok"):
            return {
                "ok": False,
                "trit": -1,
                "committed": False,
                "stage": "tx_begin",
                "error": begin_res,
                "quality": quality,
            }

        tx_id = begin_res["tx_id"]
        staging_path = Path(begin_res["staging_path"])

        # Fail-closed quality gate BEFORE committing
        if not quality["passed"] or not compile_res.ok:
            abort_res = mcp.call_one("t81.tx_abort", {"tx_id": tx_id})
            return {
                "ok": False,
                "trit": -1,
                "committed": False,
                "auto_aborted": True,
                "code": "ERR_QUALITY_GATE_FAILED" if not quality["passed"] else "ERR_TISC_COMPILE_FAILED",
                "quality": quality,
                "compile_verify": {
                    "ok": compile_res.ok,
                    "verdict": compile_res.verify_verdict,
                    "program_sha3_512": compile_res.program_sha3_512,
                    "repair_history": compile_res.repair_history,
                },
                "tx_abort": abort_res,
            "target_preserved_sha3_512": f"sha3-512:{sha3_512_hex(target_path.read_bytes())}",
            "before_sha3_512": before_sha,
        }

        staging_path.write_bytes(candidate_bytes)
        commit_res = mcp.call_one(
            "t81.tx_commit",
            {
                "tx_id": tx_id,
                "policy_path": str(policy_path),
                "agent_id": "auto_quantize_gate",
                "expected_parent_sha3_512": before_sha,
                "expected_manifest_sha3_512": candidate_sha,
                "canonfs_root": str(canon_dir),
                "sbdr_path": str(primary_sbdr_path),
                "bytecode_hex": compile_res.program_hex,
                "dualrail_fallback_count": 0,
                "repeat_sha3_identical": True,
                "auto_abort_on_deny": True,
                "source_plane": "hybrid",
                "target_plane": "deterministic",
                "transition_kind": "transition_path",
                "reproducibility_class": "deterministic",
                "hybrid_reconciled": True,
                "hybrid_verdict_trit": 1,
                "state_a_ref": before_sha,
            },
        )

    committed = bool(commit_res.get("committed", False)) and commit_res.get("trit") == 1
    return {
        "ok": committed,
        "trit": commit_res.get("trit", -1),
        "committed": committed,
        "quality": quality,
        "manifest_summary": manifest["summary"],
        "compile_verify": {
            "ok": compile_res.ok,
            "verdict": compile_res.verify_verdict,
            "program_sha3_512": compile_res.program_sha3_512,
            "instruction_count": compile_res.instruction_count,
            "matmul_count": compile_res.matmul_count,
            "repair_history": compile_res.repair_history,
            "vm_dry_run": compile_res.vm_dry_run,
        },
        "tx_commit": commit_res,
        "target_path": str(target_path),
        "target_sha3_512": f"sha3-512:{sha3_512_hex(target_path.read_bytes())}",
        "before_sha3_512": before_sha,
        "candidate_sha3_512": candidate_sha,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Autonomous ternary quantization and MCP commit gate.")
    parser.add_argument("--input", type=Path, default=None, help="Input .safetensors or .json checkpoint")
    parser.add_argument("--write-synthetic-bitnet", action="store_true", help="Generate synthetic FP32 BitNet weights")
    parser.add_argument("--root", type=Path, default=None, help="Workspace root for MCP jail and packed output")
    parser.add_argument("--threshold-factor", type=float, default=0.5)
    parser.add_argument("--max-perplexity-ratio", type=float, default=1.5)
    parser.add_argument("--min-token-agreement", type=float, default=1.0)
    parser.add_argument("--t81-bin", type=Path, default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if args.write_synthetic_bitnet:
        fp32_tensors, cfg = generate_fp32_calibration_checkpoint()
    elif args.input is not None:
        fp32_tensors, loaded_cfg = packer.load_input_checkpoint(args.input)
        cfg = {
            "d_model": loaded_cfg.get("d_model", 128),
            "d_ff": loaded_cfg.get("d_ff", 256),
            "vocab_size": loaded_cfg.get("vocab_size", 64),
            "seq_len": loaded_cfg.get("seq_len", 4),
            "num_layers": loaded_cfg.get("num_layers", 2),
        }
    else:
        raise SystemExit("Provide --input <checkpoint> or --write-synthetic-bitnet")

    if args.root is not None:
        res = run_auto_quantize_gate(
            workspace_root=args.root,
            fp32_tensors=fp32_tensors,
            cfg=cfg,
            t81_bin=args.t81_bin,
            threshold_factor=args.threshold_factor,
            max_perplexity_ratio=args.max_perplexity_ratio,
            min_token_agreement=args.min_token_agreement,
        )
    else:
        with tempfile.TemporaryDirectory() as tmp:
            res = run_auto_quantize_gate(
                workspace_root=Path(tmp),
                fp32_tensors=fp32_tensors,
                cfg=cfg,
                t81_bin=args.t81_bin,
                threshold_factor=args.threshold_factor,
                max_perplexity_ratio=args.max_perplexity_ratio,
                min_token_agreement=args.min_token_agreement,
            )

    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"ok={res['ok']} trit={res['trit']} committed={res['committed']}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
