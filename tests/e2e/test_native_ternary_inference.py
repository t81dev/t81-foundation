#!/usr/bin/env python3
"""Sprint 1 E2E Test & Benchmark: Native BitNet b1.58 Ternary Execution on T81VM."""

from __future__ import annotations

import json
import math
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import pack_ternary_model as packer  # noqa: E402


# Exact TISC v1.9.0 opcode numbers (include/t81/isa/opcodes.hpp)
OP_NOP = 0
OP_HALT = 1
OP_LOAD_IMM = 2
OP_ADD = 5
OP_DIV = 8
OP_JUMP = 10
OP_JUMP_IF_ZERO = 11
OP_MOV = 12
OP_AX_VERIFY = 24
OP_TVEC_ADD = 33
OP_TMATMUL = 34
OP_CHK_SHAPE = 45
OP_GREATER = 64
OP_TSILU = 75
OP_TRMSNORM = 77
OP_TROPE = 78
OP_TVEC_MUL = 79
OP_PRINT = 98
OP_TGET = 107
OP_TLOAD_HASH = 121
OP_EMBED = 189
OP_GATHER = 191
OP_SCATTER = 192
OP_TQUANT = 195
OP_TATTN = 196

# LiteralKind values (include/t81/isa/program.hpp)
LIT_INT = 0
LIT_FLOAT_HANDLE = 2
LIT_SYMBOL_HANDLE = 4
LIT_SHAPE_HANDLE = 6


def pack_reg_pair(r1: int, r2: int) -> int:
    return (r1 & 0xFF) | ((r2 & 0xFF) << 8)


class TiscProgramBuilder:
    """Minimal deterministic TISC .tisc archive builder matching isa/binary_io.cpp."""

    def __init__(self) -> None:
        self.insns: list[tuple[int, int, int, int, int]] = []
        self.float_pool: list[float] = []
        self.symbol_pool: list[str] = []
        self.shape_pool: list[list[int]] = []
        self.axion_policy_text: str = ""
        self._float_cache: dict[float, int] = {}
        self._sym_cache: dict[str, int] = {}
        self._shape_cache: dict[tuple[int, ...], int] = {}

    def pc(self) -> int:
        return len(self.insns)

    def intern_float(self, value: float) -> int:
        v = float(value)
        if v not in self._float_cache:
            self.float_pool.append(v)
            self._float_cache[v] = len(self.float_pool)  # 1-based
        return self._float_cache[v]

    def intern_symbol(self, sym: str) -> int:
        if sym not in self._sym_cache:
            self.symbol_pool.append(sym)
            self._sym_cache[sym] = len(self.symbol_pool)  # 1-based
        return self._sym_cache[sym]

    def intern_shape(self, dims: list[int]) -> int:
        key = tuple(int(d) for d in dims)
        if key not in self._shape_cache:
            self.shape_pool.append(list(key))
            self._shape_cache[key] = len(self.shape_pool)  # 1-based
        return self._shape_cache[key]

    def emit(self, opcode: int, a: int = 0, b: int = 0, c: int = 0, lit: int = LIT_INT) -> int:
        idx = len(self.insns)
        self.insns.append((int(opcode), int(a), int(b), int(c), int(lit)))
        return idx

    def patch_a(self, idx: int, a_val: int) -> None:
        op, _, b, c, lit = self.insns[idx]
        self.insns[idx] = (op, int(a_val), b, c, lit)

    def load_int(self, reg: int, val: int) -> int:
        return self.emit(OP_LOAD_IMM, reg, val, 0, LIT_INT)

    def load_float(self, reg: int, val: float) -> int:
        return self.emit(OP_LOAD_IMM, reg, self.intern_float(val), 0, LIT_FLOAT_HANDLE)

    def load_symbol(self, reg: int, sym: str) -> int:
        return self.emit(OP_LOAD_IMM, reg, self.intern_symbol(sym), 0, LIT_SYMBOL_HANDLE)

    def load_shape(self, reg: int, dims: list[int]) -> int:
        return self.emit(OP_LOAD_IMM, reg, self.intern_shape(dims), 0, LIT_SHAPE_HANDLE)

    def serialize(self) -> bytes:
        buf = bytearray()
        buf.extend(struct.pack("<Q", len(self.insns)))
        for op, a, b, c, lit in self.insns:
            buf.extend(struct.pack("<BiqiB", op, a, b, c, lit))
        # float_pool
        buf.extend(struct.pack("<Q", len(self.float_pool)))
        for fv in self.float_pool:
            buf.extend(struct.pack("<d", fv))
        # fraction_pool
        buf.extend(struct.pack("<Q", 0))
        # symbol_pool
        buf.extend(struct.pack("<Q", len(self.symbol_pool)))
        for s in self.symbol_pool:
            sb = s.encode("utf-8")
            buf.extend(struct.pack("<Q", len(sb)))
            buf.extend(sb)
        # tensor_pool
        buf.extend(struct.pack("<Q", 0))
        # shape_pool
        buf.extend(struct.pack("<Q", len(self.shape_pool)))
        for shp in self.shape_pool:
            buf.extend(struct.pack("<Q", len(shp)))
            if shp:
                buf.extend(struct.pack(f"<{len(shp)}i", *shp))
        # complex_pool
        buf.extend(struct.pack("<Q", 0))
        # axion_policy_text
        pol_b = self.axion_policy_text.encode("utf-8")
        buf.extend(struct.pack("<Q", len(pol_b)))
        buf.extend(pol_b)
        # type_aliases, match_metadata_text, enum_metadata
        buf.extend(struct.pack("<QQQ", 0, 0, 0))
        return bytes(buf)


def build_bitnet_forward_tisc(
    manifest: dict[str, Any],
    prompt_tokens: list[int],
    quant_threshold: float = 0.5,
) -> bytes:
    """Emit a deterministic TISC forward pass using TLoadHash, ChkShape, AxVerify, and TMatMul."""
    cfg = manifest["config"]
    d_model = int(cfg["d_model"])
    d_ff = int(cfg["d_ff"])
    vocab_size = int(cfg["vocab_size"])
    seq_len = int(cfg["seq_len"])
    num_layers = int(cfg["num_layers"])
    tensors = manifest["tensors"]
    if len(prompt_tokens) != seq_len:
        raise ValueError(f"expected {seq_len} prompt tokens, got {len(prompt_tokens)}")

    b = TiscProgramBuilder()
    fail_jumps: list[int] = []

    # Registers (avoid R0 and reserved R75..R80)
    R_SYM = 3
    R_SHP = 4
    R_ZERO = 5
    R_ONE = 6
    R_THR = 7
    R_CHK = 8
    R_AX = 9
    R_RMS_2D = 10
    R_RMS_W = 11
    R_WEMB = 12
    R_CANVAS = 13
    R_TOK = 14
    R_POS = 15
    R_VEC = 16
    R_X = 17
    R_XN = 18
    R_XQ = 19
    R_W = 20
    R_Q = 21
    R_K = 22
    R_V = 23
    R_ATTN = 24
    R_TMP = 25
    R_GATE = 26
    R_UP = 27
    R_LOGITS_2D = 28
    R_LOGITS = 29
    R_IDX = 30
    R_BEST_IDX = 31
    R_BEST_VAL = 32
    R_CUR_VAL = 33
    R_CMP = 34
    R_VOCAB = 35

    def load_checked_weight(dst_reg: int, tensor_name: str, expected_shape: list[int]) -> None:
        chash = tensors[tensor_name]["canon_hash"]
        b.load_symbol(R_SYM, chash)
        b.emit(OP_TLOAD_HASH, dst_reg, R_SYM, 0)
        b.load_shape(R_SHP, expected_shape)
        b.emit(OP_CHK_SHAPE, R_CHK, dst_reg, R_SHP)
        fail_jumps.append(b.emit(OP_JUMP_IF_ZERO, 0, R_CHK, 0))
        b.emit(OP_AX_VERIFY, R_AX, dst_reg, 0)

    b.load_int(R_ZERO, 0)
    b.load_int(R_ONE, 1)
    b.load_float(R_THR, quant_threshold)

    # Load unit RMSNorm weight [1, d_model] -> GATHER row 0 -> [d_model]
    load_checked_weight(R_RMS_2D, "model.norm_unit.weight", [1, d_model])
    b.emit(OP_GATHER, R_RMS_W, R_RMS_2D, pack_reg_pair(R_ZERO, R_ZERO))

    # Load embedding table [vocab_size, d_model] and zero canvas [seq_len, d_model]
    load_checked_weight(R_WEMB, "model.embed_tokens.weight", [vocab_size, d_model])
    load_checked_weight(R_CANVAS, "model.zero_canvas", [seq_len, d_model])

    b.emit(OP_MOV, R_X, R_CANVAS, 0)
    for pos, tok in enumerate(prompt_tokens):
        b.load_int(R_TOK, tok)
        b.load_int(R_POS, pos)
        b.emit(OP_EMBED, R_VEC, R_WEMB, R_TOK)
        b.emit(OP_SCATTER, R_X, R_X, pack_reg_pair(R_POS, R_VEC))

    # Transformer layers
    for layer_idx in range(num_layers):
        prefix = f"model.layers.{layer_idx}"
        # Attention pre-norm + ternary input quantization
        b.emit(OP_TRMSNORM, R_XN, R_X, R_RMS_W)
        b.emit(OP_TQUANT, R_XQ, R_XN, R_THR)

        load_checked_weight(R_W, f"{prefix}.self_attn.q_proj.weight", [d_model, d_model])
        b.emit(OP_TMATMUL, R_Q, R_XQ, R_W)

        load_checked_weight(R_W, f"{prefix}.self_attn.k_proj.weight", [d_model, d_model])
        b.emit(OP_TMATMUL, R_K, R_XQ, R_W)

        load_checked_weight(R_W, f"{prefix}.self_attn.v_proj.weight", [d_model, d_model])
        b.emit(OP_TMATMUL, R_V, R_XQ, R_W)

        b.load_int(R_POS, 0)
        b.emit(OP_TROPE, R_Q, R_Q, R_POS)
        b.emit(OP_TROPE, R_K, R_K, R_POS)
        b.emit(OP_TQUANT, R_V, R_V, R_THR)
        b.emit(OP_TATTN, R_ATTN, R_Q, pack_reg_pair(R_K, R_V))

        b.emit(OP_TQUANT, R_ATTN, R_ATTN, R_THR)
        load_checked_weight(R_W, f"{prefix}.self_attn.o_proj.weight", [d_model, d_model])
        b.emit(OP_TMATMUL, R_TMP, R_ATTN, R_W)
        b.emit(OP_TVEC_ADD, R_X, R_X, R_TMP)

        # SwiGLU MLP block
        b.emit(OP_TRMSNORM, R_XN, R_X, R_RMS_W)
        b.emit(OP_TQUANT, R_XQ, R_XN, R_THR)

        load_checked_weight(R_W, f"{prefix}.mlp.gate_proj.weight", [d_model, d_ff])
        b.emit(OP_TMATMUL, R_GATE, R_XQ, R_W)

        load_checked_weight(R_W, f"{prefix}.mlp.up_proj.weight", [d_model, d_ff])
        b.emit(OP_TMATMUL, R_UP, R_XQ, R_W)

        b.emit(OP_TSILU, R_GATE, R_GATE, 0)
        b.emit(OP_TVEC_MUL, R_TMP, R_GATE, R_UP)
        b.emit(OP_TQUANT, R_TMP, R_TMP, R_THR)

        load_checked_weight(R_W, f"{prefix}.mlp.down_proj.weight", [d_ff, d_model])
        b.emit(OP_TMATMUL, R_TMP, R_TMP, R_W)
        b.emit(OP_TVEC_ADD, R_X, R_X, R_TMP)

    # Final norm + LM head projection -> [seq_len, vocab_size] -> gather last token -> ArgMax
    b.emit(OP_TRMSNORM, R_XN, R_X, R_RMS_W)
    b.emit(OP_TQUANT, R_XQ, R_XN, R_THR)
    load_checked_weight(R_W, "lm_head.weight", [d_model, vocab_size])
    b.emit(OP_TMATMUL, R_LOGITS_2D, R_XQ, R_W)

    b.load_int(R_POS, seq_len - 1)
    b.emit(OP_GATHER, R_LOGITS, R_LOGITS_2D, pack_reg_pair(R_POS, R_ZERO))

    # Deterministic ArgMax over logits[0..vocab_size-1]
    b.load_int(R_BEST_IDX, 0)
    b.emit(OP_TGET, R_BEST_VAL, R_LOGITS, R_BEST_IDX)
    b.load_int(R_IDX, 1)
    b.load_int(R_VOCAB, vocab_size)

    loop_pc = b.pc()
    b.emit(OP_GREATER, R_CMP, R_VOCAB, R_IDX)
    end_loop_jump = b.emit(OP_JUMP_IF_ZERO, 0, R_CMP, 0)
    b.emit(OP_TGET, R_CUR_VAL, R_LOGITS, R_IDX)
    b.emit(OP_GREATER, R_CMP, R_CUR_VAL, R_BEST_VAL)
    skip_update_jump = b.emit(OP_JUMP_IF_ZERO, 0, R_CMP, 0)
    b.emit(OP_MOV, R_BEST_VAL, R_CUR_VAL, 0)
    b.emit(OP_MOV, R_BEST_IDX, R_IDX, 0)
    after_update_pc = b.pc()
    b.patch_a(skip_update_jump, after_update_pc)
    b.emit(OP_ADD, R_IDX, R_IDX, R_ONE)
    b.emit(OP_JUMP, loop_pc, 0, 0)

    after_loop_pc = b.pc()
    b.patch_a(end_loop_jump, after_loop_pc)
    b.emit(OP_MOV, 2, R_BEST_IDX, 0)
    b.emit(OP_PRINT, 2, 0, 0)
    done_jump = b.emit(OP_JUMP, 0, 0, 0)

    # Shape check failure landing (traps before Halt)
    fail_pc = b.pc()
    for fj in fail_jumps:
        b.patch_a(fj, fail_pc)
    b.load_int(60, 0)
    b.load_int(61, 1)
    b.emit(OP_DIV, 62, 61, 60)

    halt_pc = b.pc()
    b.patch_a(done_jump, halt_pc)
    b.emit(OP_HALT, 0, 0, 0)
    return b.serialize()


def _f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def _ref_rmsnorm(x: list[list[float]], w: list[float], eps: float = 1e-6) -> list[list[float]]:
    out = []
    wf = [_f32(v) for v in w]
    for row in x:
        rf = [_f32(v) for v in row]
        ss = _f32(0.0)
        for v in rf:
            ss = _f32(ss + _f32(v * v))
        mean_ss = _f32(_f32(ss / _f32(len(rf))) + _f32(eps))
        inv = _f32(1.0 / math.sqrt(mean_ss))
        out.append([_f32(_f32(v * inv) * wi) for v, wi in zip(rf, wf)])
    return out


def _ref_tquant(x: list[list[float]], thr: float = 0.5) -> list[list[float]]:
    out = []
    for row in x:
        qrow = []
        for v in row:
            fv = _f32(v)
            if fv > thr:
                qrow.append(1.0)
            elif fv < -thr:
                qrow.append(-1.0)
            else:
                qrow.append(0.0)
        out.append(qrow)
    return out


def _ref_matmul(a: list[list[float]], b_mat: list[list[float]]) -> list[list[float]]:
    M = len(a)
    K = len(a[0])
    N = len(b_mat[0])
    out = []
    for i in range(M):
        row = []
        for j in range(N):
            acc = 0.0
            for k in range(K):
                av = a[i][k]
                bv = b_mat[k][j]
                if av != 0.0 and bv != 0.0:
                    acc += av * bv
            row.append(_f32(acc))
        out.append(row)
    return out


def _ref_rope(x: list[list[float]], pos: int = 0) -> list[list[float]]:
    head_dim = len(x[0])
    cos_t = []
    sin_t = []
    for j in range(0, head_dim, 2):
        freq = 1.0 / (10000.0 ** (float(j) / float(head_dim)))
        ang = float(pos) * freq
        cos_t.append(_f32(math.cos(ang)))
        sin_t.append(_f32(math.sin(ang)))
    out = []
    for row in x:
        r = list(row)
        for j in range(0, head_dim, 2):
            v0 = _f32(r[j])
            v1 = _f32(r[j + 1])
            fc = cos_t[j // 2]
            fs = sin_t[j // 2]
            r[j] = _f32(_f32(v0 * fc) - _f32(v1 * fs))
            r[j + 1] = _f32(_f32(v0 * fs) + _f32(v1 * fc))
        out.append(r)
    return out


def _ref_tattn(q: list[list[float]], k: list[list[float]], v: list[list[float]]) -> list[list[float]]:
    qq = _ref_tquant(q, 0.5)
    kk = _ref_tquant(k, 0.5)
    seq_q = len(qq)
    head_q = len(qq[0])
    seq_k = len(kk)
    head_v = len(v[0])
    kt = [[kk[s][h] for s in range(seq_k)] for h in range(head_q)]
    scores = _ref_matmul(qq, kt)
    scale = _f32(1.0 / math.sqrt(float(head_q)))
    probs: list[list[float]] = []
    for i in range(seq_q):
        scaled = [_f32(scores[i][j] * scale) for j in range(seq_k)]
        rmax = max(scaled)
        exps = [_f32(math.exp(_f32(s - rmax))) for s in scaled]
        rsum = _f32(0.0)
        for e in exps:
            rsum = _f32(rsum + e)
        probs.append([_f32(e / rsum) for e in exps])
    out = [[0.0] * head_v for _ in range(seq_q)]
    for i in range(seq_q):
        for p in range(seq_k):
            alpha = probs[i][p]
            if alpha == 0.0:
                continue
            for j in range(head_v):
                out[i][j] = _f32(out[i][j] + _f32(alpha * _f32(v[p][j])))
    return out


def _ref_silu(x: list[list[float]]) -> list[list[float]]:
    out = []
    for row in x:
        out.append([_f32(_f32(v) / _f32(1.0 + _f32(math.exp(_f32(-v))))) for v in row])
    return out


def reference_bitnet_forward(
    weights_dir: Path,
    manifest: dict[str, Any],
    prompt_tokens: list[int],
    quant_threshold: float = 0.5,
) -> tuple[int, list[float]]:
    cfg = manifest["config"]
    num_layers = int(cfg["num_layers"])

    def load_mat(name: str) -> list[list[float]]:
        rel = manifest["tensors"][name]["shard_relpath"]
        K, N, flat = packer.unpack_sbdr1t2d((weights_dir / rel).read_bytes())
        return [[float(flat[r * N + c]) for c in range(N)] for r in range(K)]

    rms_w = load_mat("model.norm_unit.weight")[0]
    w_emb = load_mat("model.embed_tokens.weight")
    x = [list(w_emb[tok]) for tok in prompt_tokens]

    for layer_idx in range(num_layers):
        prefix = f"model.layers.{layer_idx}"
        xn = _ref_rmsnorm(x, rms_w)
        xq = _ref_tquant(xn, quant_threshold)
        q = _ref_matmul(xq, load_mat(f"{prefix}.self_attn.q_proj.weight"))
        k = _ref_matmul(xq, load_mat(f"{prefix}.self_attn.k_proj.weight"))
        v = _ref_matmul(xq, load_mat(f"{prefix}.self_attn.v_proj.weight"))
        q = _ref_rope(q, 0)
        k = _ref_rope(k, 0)
        v = _ref_tquant(v, quant_threshold)
        attn = _ref_tattn(q, k, v)
        attn_q = _ref_tquant(attn, quant_threshold)
        o_out = _ref_matmul(attn_q, load_mat(f"{prefix}.self_attn.o_proj.weight"))
        x = [[_f32(a + b) for a, b in zip(rx, ro)] for rx, ro in zip(x, o_out)]

        xn2 = _ref_rmsnorm(x, rms_w)
        xq2 = _ref_tquant(xn2, quant_threshold)
        gate = _ref_matmul(xq2, load_mat(f"{prefix}.mlp.gate_proj.weight"))
        up = _ref_matmul(xq2, load_mat(f"{prefix}.mlp.up_proj.weight"))
        gate_act = _ref_silu(gate)
        prod = [[_f32(g * u) for g, u in zip(rg, ru)] for rg, ru in zip(gate_act, up)]
        prod_q = _ref_tquant(prod, quant_threshold)
        down = _ref_matmul(prod_q, load_mat(f"{prefix}.mlp.down_proj.weight"))
        x = [[_f32(a + b) for a, b in zip(rx, rd)] for rx, rd in zip(x, down)]

    xn_f = _ref_rmsnorm(x, rms_w)
    xq_f = _ref_tquant(xn_f, quant_threshold)
    logits_2d = _ref_matmul(xq_f, load_mat("lm_head.weight"))
    last_logits = logits_2d[-1]
    best_idx = 0
    best_val = last_logits[0]
    for i in range(1, len(last_logits)):
        if last_logits[i] > best_val:
            best_val = last_logits[i]
            best_idx = i
    return best_idx, last_logits


def mcp_exchange(t81_bin: Path, root: Path, requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
    payload = "".join(json.dumps(r) + "\n" for r in requests)
    proc = subprocess.run(
        [str(t81_bin), "mcp", "serve", "--root", str(root)],
        input=payload,
        capture_output=True,
        text=True,
        check=True,
    )
    out = []
    for line in proc.stdout.splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


class NativeTernaryInferenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.t81_bin = REPO_ROOT / "build" / "t81"
        if not cls.t81_bin.is_file():
            raise unittest.SkipTest(f"missing built binary: {cls.t81_bin}")

    def test_bitnet_forward_pass_parity_sparsity_and_determinism(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            work = Path(td)
            sf_path = work / "bitnet_model.safetensors"
            packed_dir = work / "packed_model"
            canon_root = work / ".t81_canonfs"

            tensors, cfg = packer.generate_synthetic_bitnet_weights(
                d_model=128,
                d_ff=256,
                vocab_size=64,
                seq_len=4,
                num_layers=2,
                sparsity=0.75,
                seed=81,
            )
            packer.write_safetensors(sf_path, tensors, metadata={k: str(v) for k, v in cfg.items()})
            loaded_tensors, loaded_cfg = packer.load_input_checkpoint(sf_path)
            # Attach original config dims cleanly
            cfg_merged = dict(cfg)
            cfg_merged["source"] = loaded_cfg["source"]
            manifest = packer.pack_model_to_canonfs(
                tensors=loaded_tensors,
                out_dir=packed_dir,
                canonfs_root=canon_root,
                t81_bin=self.t81_bin,
                config=cfg_merged,
            )
            policy_path = Path(manifest["axion_policy_path"])

            prompts = [[3, 17, 41, 7], [12, 5, 29, 53]]
            observed_tokens: list[int] = []
            last_vm_json: dict[str, Any] = {}

            for idx, prompt in enumerate(prompts):
                ref_token, _ = reference_bitnet_forward(packed_dir, manifest, prompt)
                tisc_bytes = build_bitnet_forward_tisc(manifest, prompt)
                tisc_path = work / f"forward_{idx}.tisc"
                tisc_path.write_bytes(tisc_bytes)

                proc = subprocess.run(
                    [
                        str(self.t81_bin),
                        "vm",
                        "run",
                        str(tisc_path),
                        "--canonfs-root",
                        str(canon_root),
                        "--policy",
                        str(policy_path),
                        "--verify-determinism",
                        "--json",
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, f"vm run failed: {proc.stderr}\n{proc.stdout}")
                vm_res = json.loads(proc.stdout)
                last_vm_json = vm_res

                self.assertTrue(vm_res["ok"])
                self.assertTrue(vm_res["halted"])
                self.assertTrue(vm_res["repeat_sha3_identical"])
                self.assertEqual(vm_res["execution_sha3_512"], vm_res["repeat_execution_sha3_512"])
                self.assertEqual(vm_res["register_2"], ref_token)
                self.assertEqual(vm_res["printed_output"], [str(ref_token)])
                self.assertGreater(vm_res["dualrail_fastpath_hits"], 0)
                self.assertGreater(vm_res["dualrail_sparse128_hits"], 0)
                self.assertGreater(vm_res["dualrail_sparse128_blocks_skipped"], 0)
                self.assertEqual(vm_res["dualrail_fallback_count"], 0)
                observed_tokens.append(ref_token)

                # Verify end-to-end execution via native MCP verify_subgraph + run_subgraph too
                mcp_resps = mcp_exchange(
                    self.t81_bin,
                    work,
                    [
                        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                        {
                            "jsonrpc": "2.0",
                            "id": 2,
                            "method": "tools/call",
                            "params": {
                                "name": "t81.verify_subgraph",
                                "arguments": {"bytecode_path": str(tisc_path)},
                            },
                        },
                        {
                            "jsonrpc": "2.0",
                            "id": 3,
                            "method": "tools/call",
                            "params": {
                                "name": "t81.run_subgraph",
                                "arguments": {
                                    "bytecode_path": str(tisc_path),
                                    "policy_path": str(policy_path),
                                    "canonfs_root": str(canon_root),
                                },
                            },
                        },
                    ],
                )
                vr = mcp_resps[1]["result"]["structured"]
                rr = mcp_resps[2]["result"]["structured"]
                self.assertTrue(vr["ok"], vr)
                self.assertEqual(vr["verdict"], "VERIFIED_OK")
                self.assertEqual(vr["matmul_count"], cfg["num_layers"] * 7 + 1)
                self.assertTrue(rr["ok"], rr)
                self.assertTrue(rr["halted"])
                self.assertEqual(rr["register_2"], ref_token)
                self.assertEqual(rr["printed_output"], [str(ref_token)])
                self.assertGreater(rr["dualrail_sparse128_blocks_skipped"], 0)
                self.assertEqual(rr["dualrail_fallback_count"], 0)

            # Fail-closed check: removing a hash from policy must deny TLoadHash
            bad_policy = work / "denied.apl"
            lm_hash = manifest["tensors"]["lm_head.weight"]["canon_hash"]
            kept_hashes = " ".join(
                f'"{e["canon_hash"]}"'
                for k, e in sorted(manifest["tensors"].items())
                if e["canon_hash"] != lm_hash
            )
            bad_policy.write_text(
                f"(policy\n  (tier 6)\n  (allowed-tensor-hashes [{kept_hashes}]))\n",
                encoding="utf-8",
            )
            deny_proc = subprocess.run(
                [
                    str(self.t81_bin),
                    "vm",
                    "run",
                    str(work / "forward_0.tisc"),
                    "--canonfs-root",
                    str(canon_root),
                    "--policy",
                    str(bad_policy),
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(deny_proc.returncode, 0)
            deny_res = json.loads(deny_proc.stdout)
            self.assertFalse(deny_res["ok"])
            self.assertEqual(deny_res["trap"], "SecurityFault")

            print(
                json.dumps(
                    {
                        "prompts_tested": prompts,
                        "predicted_tokens": observed_tokens,
                        "zero_trit_pct": manifest["summary"]["overall_zero_trit_pct"],
                        "manifest_sparse128_skip_pct": manifest["summary"]["sparse128_block_skip_pct"],
                        "vm_dualrail_fastpath_hits": last_vm_json["dualrail_fastpath_hits"],
                        "vm_dualrail_sparse128_hits": last_vm_json["dualrail_sparse128_hits"],
                        "vm_dualrail_sparse128_blocks_skipped": last_vm_json[
                            "dualrail_sparse128_blocks_skipped"
                        ],
                        "vm_dualrail_fallback_count": last_vm_json["dualrail_fallback_count"],
                        "repeat_sha3_identical": last_vm_json["repeat_sha3_identical"],
                        "execution_sha3_512": last_vm_json["execution_sha3_512"],
                    },
                    indent=2,
                )
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
