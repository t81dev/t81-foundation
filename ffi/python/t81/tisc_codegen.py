#!/usr/bin/env python3
"""Structured TISC Graph Compiler & Closed-Loop Verifier/Repair Engine (Sprint 2).

Translates high-level tensor layer specifications (shapes, CanonFS/SBDR1T2D
tensor hashes, and required AxVerify policy guards) into deterministic TISC
v1.9.0 ``Program`` archives, then drives ``t81 mcp serve`` (``t81.verify_subgraph``
and ``t81.run_subgraph``) + ``t81 vm run --verify-determinism`` in an automated
verify-and-repair loop before emitting the verified bytecode artifact.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
from typing import Any

# Exact TISC v1.9.0 opcode numbers (include/t81/isa/opcodes.hpp)
OP_NOP = 0
OP_HALT = 1
OP_LOAD_IMM = 2
OP_LOAD = 3
OP_STORE = 4
OP_ADD = 5
OP_SUB = 6
OP_MUL = 7
OP_DIV = 8
OP_MOD = 9
OP_JUMP = 10
OP_JUMP_IF_ZERO = 11
OP_MOV = 12
OP_INC = 13
OP_DEC = 14
OP_CMP = 15
OP_AX_VERIFY = 24
OP_JUMP_IF_NOT_ZERO = 25
OP_TRAP = 28
OP_I2F = 29
OP_F2I = 30
OP_TVEC_ADD = 33
OP_TMATMUL = 34
OP_TTEN_DOT = 35
OP_FADD = 36
OP_FSUB = 37
OP_FMUL = 38
OP_FDIV = 39
OP_CHK_SHAPE = 45
OP_LESS = 62
OP_LESS_EQUAL = 63
OP_GREATER = 64
OP_GREATER_EQUAL = 65
OP_EQUAL = 66
OP_NOT_EQUAL = 67
OP_WEIGHTS_LOAD = 72
OP_TEXP = 73
OP_TSQRT = 74
OP_TSILU = 75
OP_TSOFTMAX = 76
OP_TRMSNORM = 77
OP_TROPE = 78
OP_TVEC_MUL = 79
OP_TTRANSPOSE = 80
OP_PRINT = 98
OP_TGET = 107
OP_TNEW = 108
OP_TSET = 109
OP_TLOAD_HASH = 121
OP_TSHAPE = 186
OP_EMBED = 189
OP_WLOAD = 190
OP_GATHER = 191
OP_SCATTER = 192
OP_TWMATMUL = 194
OP_TQUANT = 195
OP_TATTN = 196
OP_TWEMBED = 197
OP_TERNACCUM = 198
OP_TACT = 199
OP_TVEC_SUB = 205

# LiteralKind values (include/t81/isa/program.hpp)
LIT_INT = 0
LIT_FLOAT_HANDLE = 2
LIT_SYMBOL_HANDLE = 4
LIT_SHAPE_HANDLE = 6

RESERVED_ZERO_REG = 0
RESERVED_SYS_REG_START = 75
RESERVED_SYS_REG_END = 80

LOAD_OPCODES = frozenset({OP_WEIGHTS_LOAD, OP_TLOAD_HASH, OP_WLOAD})
MATMUL_OPCODES = frozenset({OP_TMATMUL, OP_TWMATMUL})
JUMP_OPCODES = frozenset({OP_JUMP, OP_JUMP_IF_ZERO, OP_JUMP_IF_NOT_ZERO})
VERIFY_SAFE_OPCODES = frozenset({
    OP_NOP,
    OP_LOAD_IMM,
    OP_MOV,
    OP_ADD,
    OP_SUB,
    OP_MUL,
    OP_DIV,
    OP_MOD,
    OP_INC,
    OP_DEC,
    OP_CMP,
    OP_LESS,
    OP_LESS_EQUAL,
    OP_GREATER,
    OP_GREATER_EQUAL,
    OP_EQUAL,
    OP_NOT_EQUAL,
    OP_I2F,
    OP_F2I,
    OP_FADD,
    OP_FSUB,
    OP_FMUL,
    OP_FDIV,
    OP_TVEC_ADD,
    OP_TVEC_SUB,
    OP_TVEC_MUL,
    OP_TTRANSPOSE,
    OP_TRMSNORM,
    OP_TROPE,
    OP_TSILU,
    OP_TSOFTMAX,
    OP_TEXP,
    OP_TSQRT,
    OP_TTEN_DOT,
    OP_TATTN,
    OP_EMBED,
    OP_TWEMBED,
    OP_GATHER,
    OP_SCATTER,
    OP_TQUANT,
    OP_TACT,
    OP_TERNACCUM,
    OP_TGET,
    OP_TSHAPE,
    OP_TNEW,
    OP_TSET,
    OP_PRINT,
    OP_JUMP,
    OP_JUMP_IF_ZERO,
    OP_JUMP_IF_NOT_ZERO,
    OP_WEIGHTS_LOAD,
    OP_TLOAD_HASH,
    OP_WLOAD,
    OP_CHK_SHAPE,
    OP_AX_VERIFY,
    OP_TMATMUL,
    OP_TWMATMUL,
    OP_HALT,
})


def sha3_512_hex(data: bytes) -> str:
    return hashlib.sha3_512(data).hexdigest()


def pack_reg_pair(r1: int, r2: int) -> int:
    return (r1 & 0xFF) | ((r2 & 0xFF) << 8)


def unpack_reg_pair(val: int) -> tuple[int, int]:
    return (val & 0xFF, (val >> 8) & 0xFF)


def default_t81_bin() -> Path:
    env_bin = os.environ.get("T81_BIN")
    if env_bin and Path(env_bin).is_file():
        return Path(env_bin)
    repo_root = Path(__file__).resolve().parents[3]
    cand = repo_root / ("build/t81.exe" if os.name == "nt" else "build/t81")
    if cand.is_file():
        return cand
    raise FileNotFoundError(f"Could not locate t81 CLI binary at {cand}; set T81_BIN")


@dataclass
class TiscInsn:
    opcode: int
    a: int = 0
    b: int = 0
    c: int = 0
    lit_kind: int = LIT_INT


class TiscProgramBuilder:
    """Deterministic TISC v1.9.0 Program archive & raw bytecode builder/decoder."""

    def __init__(self) -> None:
        self.insns: list[TiscInsn] = []
        self.float_pool: list[float] = []
        self.symbol_pool: list[str] = []
        self.shape_pool: list[list[int]] = []
        self.axion_policy_text: str = ""
        self._float_cache: dict[float, int] = {}
        self._sym_cache: dict[str, int] = {}
        self._shape_cache: dict[tuple[int, ...], int] = {}

    def clone(self) -> TiscProgramBuilder:
        out = TiscProgramBuilder()
        out.insns = [TiscInsn(i.opcode, i.a, i.b, i.c, i.lit_kind) for i in self.insns]
        out.float_pool = list(self.float_pool)
        out.symbol_pool = list(self.symbol_pool)
        out.shape_pool = [list(s) for s in self.shape_pool]
        out.axion_policy_text = self.axion_policy_text
        out._rebuild_caches()
        return out

    def _rebuild_caches(self) -> None:
        self._float_cache = {v: i + 1 for i, v in enumerate(self.float_pool)}
        self._sym_cache = {v: i + 1 for i, v in enumerate(self.symbol_pool)}
        self._shape_cache = {tuple(v): i + 1 for i, v in enumerate(self.shape_pool)}

    def pc(self) -> int:
        return len(self.insns)

    def intern_float(self, val: float) -> int:
        v = float(val)
        if v not in self._float_cache:
            self.float_pool.append(v)
            self._float_cache[v] = len(self.float_pool)
        return self._float_cache[v]

    def intern_symbol(self, sym: str) -> int:
        if sym not in self._sym_cache:
            self.symbol_pool.append(sym)
            self._sym_cache[sym] = len(self.symbol_pool)
        return self._sym_cache[sym]

    def intern_shape(self, dims: list[int]) -> int:
        key = tuple(int(d) for d in dims)
        if key not in self._shape_cache:
            self.shape_pool.append(list(key))
            self._shape_cache[key] = len(self.shape_pool)
        return self._shape_cache[key]

    def emit(self, opcode: int, a: int = 0, b: int = 0, c: int = 0, lit: int = LIT_INT) -> int:
        idx = len(self.insns)
        self.insns.append(TiscInsn(int(opcode), int(a), int(b), int(c), int(lit)))
        return idx

    def patch_a(self, idx: int, a_val: int) -> None:
        self.insns[idx].a = int(a_val)

    def load_int(self, reg: int, val: int) -> int:
        return self.emit(OP_LOAD_IMM, reg, val, 0, LIT_INT)

    def load_float(self, reg: int, val: float) -> int:
        return self.emit(OP_LOAD_IMM, reg, self.intern_float(val), 0, LIT_FLOAT_HANDLE)

    def load_symbol(self, reg: int, sym: str) -> int:
        return self.emit(OP_LOAD_IMM, reg, self.intern_symbol(sym), 0, LIT_SYMBOL_HANDLE)

    def load_shape(self, reg: int, dims: list[int]) -> int:
        return self.emit(OP_LOAD_IMM, reg, self.intern_shape(dims), 0, LIT_SHAPE_HANDLE)

    def serialize_archive(self) -> bytes:
        """Serialize as a full TISC Program archive matching isa/binary_io.cpp."""
        buf = bytearray()
        buf.extend(struct.pack("<Q", len(self.insns)))
        for insn in self.insns:
            buf.extend(struct.pack("<BiqiB", insn.opcode, insn.a, insn.b, insn.c, insn.lit_kind))
        buf.extend(struct.pack("<Q", len(self.float_pool)))
        for fv in self.float_pool:
            buf.extend(struct.pack("<d", fv))
        buf.extend(struct.pack("<Q", 0))  # fraction_pool
        buf.extend(struct.pack("<Q", len(self.symbol_pool)))
        for sym in self.symbol_pool:
            sb = sym.encode("utf-8")
            buf.extend(struct.pack("<Q", len(sb)))
            buf.extend(sb)
        buf.extend(struct.pack("<Q", 0))  # tensor_pool
        buf.extend(struct.pack("<Q", len(self.shape_pool)))
        for shp in self.shape_pool:
            buf.extend(struct.pack("<Q", len(shp)))
            if shp:
                buf.extend(struct.pack(f"<{len(shp)}i", *shp))
        buf.extend(struct.pack("<Q", 0))  # complex_pool
        pol_b = self.axion_policy_text.encode("utf-8")
        buf.extend(struct.pack("<Q", len(pol_b)))
        buf.extend(pol_b)
        buf.extend(struct.pack("<QQQ", 0, 0, 0))
        return bytes(buf)

    def serialize_raw_13byte(self) -> bytes:
        """Serialize compact raw 13-byte TISC stream (<Biii per instruction)."""
        buf = bytearray()
        for insn in self.insns:
            buf.extend(struct.pack("<Biii", insn.opcode, insn.a, insn.b, insn.c))
        return bytes(buf)

    @classmethod
    def parse_archive(cls, data: bytes) -> TiscProgramBuilder:
        off = 0

        def take(fmt: str) -> tuple[Any, ...]:
            nonlocal off
            sz = struct.calcsize(fmt)
            if off + sz > len(data):
                raise ValueError("truncated TISC archive")
            vals = struct.unpack_from(fmt, data, off)
            off += sz
            return vals

        prog = cls()
        (n_insns,) = take("<Q")
        for _ in range(n_insns):
            op, a, b, c, lit = take("<BiqiB")
            prog.insns.append(TiscInsn(op, a, b, c, lit))
        (n_floats,) = take("<Q")
        for _ in range(n_floats):
            (fv,) = take("<d")
            prog.float_pool.append(fv)
        (n_frac,) = take("<Q")
        for _ in range(n_frac):
            (nb,) = take("<Q")
            off += nb
        (n_sym,) = take("<Q")
        for _ in range(n_sym):
            (nb,) = take("<Q")
            prog.symbol_pool.append(data[off : off + nb].decode("utf-8"))
            off += nb
        (n_tens,) = take("<Q")
        if n_tens != 0:
            raise ValueError("inline tensor_pool deserialization is unsupported; use CanonFS")
        (n_shapes,) = take("<Q")
        for _ in range(n_shapes):
            (ndim,) = take("<Q")
            dims = list(take(f"<{ndim}i")) if ndim > 0 else []
            prog.shape_pool.append(dims)
        (n_cmp,) = take("<Q")
        off += n_cmp * 16
        if off + 8 <= len(data):
            (pol_len,) = take("<Q")
            prog.axion_policy_text = data[off : off + pol_len].decode("utf-8")
        prog._rebuild_caches()
        return prog


@dataclass
class TensorWeightSpec:
    name: str
    canon_hash: str
    shape: list[int]
    shard_path: str | None = None


@dataclass
class LayerOpSpec:
    op: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class TiscGraphSpec:
    """High-level tensor graph IR compiled to verified TISC bytecode."""

    weights: dict[str, TensorWeightSpec]
    ops: list[LayerOpSpec]
    axion_policy_text: str = ""
    quant_threshold: float = 0.5
    inject_faults: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_manifest_forward(
        cls,
        manifest: dict[str, Any],
        prompt_tokens: list[int],
        quant_threshold: float = 0.5,
        weights_dir: Path | None = None,
        inject_faults: dict[str, Any] | None = None,
    ) -> TiscGraphSpec:
        cfg = manifest["config"]
        d_model = int(cfg["d_model"])
        d_ff = int(cfg["d_ff"])
        vocab_size = int(cfg["vocab_size"])
        seq_len = int(cfg["seq_len"])
        num_layers = int(cfg["num_layers"])
        if len(prompt_tokens) != seq_len:
            raise ValueError(f"expected {seq_len} prompt tokens, got {len(prompt_tokens)}")

        weights: dict[str, TensorWeightSpec] = {}
        for tname, entry in manifest["tensors"].items():
            spath = str(weights_dir / entry["shard_relpath"]) if weights_dir else None
            weights[tname] = TensorWeightSpec(
                name=tname,
                canon_hash=str(entry["canon_hash"]),
                shape=[int(d) for d in entry["shape"]],
                shard_path=spath,
            )

        ops: list[LayerOpSpec] = [
            LayerOpSpec(
                op="load_row0",
                params={"weight": "model.norm_unit.weight", "expected_shape": [1, d_model], "out": "rms_w"},
            ),
            LayerOpSpec(
                op="embed",
                params={
                    "tokens": list(prompt_tokens),
                    "table": "model.embed_tokens.weight",
                    "table_shape": [vocab_size, d_model],
                    "canvas": "model.zero_canvas",
                    "canvas_shape": [seq_len, d_model],
                    "out": "x",
                },
            ),
        ]
        for layer_idx in range(num_layers):
            prefix = f"model.layers.{layer_idx}"
            ops.extend([
                LayerOpSpec("rmsnorm", {"x": "x", "rms_w": "rms_w", "out": "xn"}),
                LayerOpSpec("tquant", {"x": "xn", "threshold": quant_threshold, "out": "xq"}),
                LayerOpSpec("linear", {"x": "xq", "weight": f"{prefix}.self_attn.q_proj.weight", "expected_shape": [d_model, d_model], "out": "q"}),
                LayerOpSpec("linear", {"x": "xq", "weight": f"{prefix}.self_attn.k_proj.weight", "expected_shape": [d_model, d_model], "out": "k"}),
                LayerOpSpec("linear", {"x": "xq", "weight": f"{prefix}.self_attn.v_proj.weight", "expected_shape": [d_model, d_model], "out": "v"}),
                LayerOpSpec("rope", {"x": "q", "pos": 0, "out": "q"}),
                LayerOpSpec("rope", {"x": "k", "pos": 0, "out": "k"}),
                LayerOpSpec("tquant", {"x": "v", "threshold": quant_threshold, "out": "v"}),
                LayerOpSpec("tattn", {"q": "q", "k": "k", "v": "v", "out": "attn"}),
                LayerOpSpec("tquant", {"x": "attn", "threshold": quant_threshold, "out": "attn_q"}),
                LayerOpSpec("linear", {"x": "attn_q", "weight": f"{prefix}.self_attn.o_proj.weight", "expected_shape": [d_model, d_model], "out": "o_out"}),
                LayerOpSpec("add", {"lhs": "x", "rhs": "o_out", "out": "x"}),
                LayerOpSpec("rmsnorm", {"x": "x", "rms_w": "rms_w", "out": "xn2"}),
                LayerOpSpec("tquant", {"x": "xn2", "threshold": quant_threshold, "out": "xq2"}),
                LayerOpSpec("linear", {"x": "xq2", "weight": f"{prefix}.mlp.gate_proj.weight", "expected_shape": [d_model, d_ff], "out": "gate"}),
                LayerOpSpec("linear", {"x": "xq2", "weight": f"{prefix}.mlp.up_proj.weight", "expected_shape": [d_model, d_ff], "out": "up"}),
                LayerOpSpec("silu", {"x": "gate", "out": "gate_act"}),
                LayerOpSpec("mul", {"lhs": "gate_act", "rhs": "up", "out": "mlp_prod"}),
                LayerOpSpec("tquant", {"x": "mlp_prod", "threshold": quant_threshold, "out": "mlp_q"}),
                LayerOpSpec("linear", {"x": "mlp_q", "weight": f"{prefix}.mlp.down_proj.weight", "expected_shape": [d_ff, d_model], "out": "down"}),
                LayerOpSpec("add", {"lhs": "x", "rhs": "down", "out": "x"}),
            ])

        ops.extend([
            LayerOpSpec("rmsnorm", {"x": "x", "rms_w": "rms_w", "out": "xn_f"}),
            LayerOpSpec("tquant", {"x": "xn_f", "threshold": quant_threshold, "out": "xq_f"}),
            LayerOpSpec("linear", {"x": "xq_f", "weight": "lm_head.weight", "expected_shape": [d_model, vocab_size], "out": "logits_2d"}),
            LayerOpSpec("gather", {"x": "logits_2d", "index": seq_len - 1, "axis": 0, "out": "logits"}),
            LayerOpSpec("argmax", {"x": "logits", "vocab_size": vocab_size, "out_reg": 2}),
        ])
        return cls(
            weights=weights,
            ops=ops,
            quant_threshold=quant_threshold,
            inject_faults=dict(inject_faults or {}),
        )

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> TiscGraphSpec:
        weights: dict[str, TensorWeightSpec] = {}
        for name, item in payload.get("weights", {}).items():
            weights[name] = TensorWeightSpec(
                name=name,
                canon_hash=str(item["canon_hash"]),
                shape=[int(d) for d in item["shape"]],
                shard_path=item.get("shard_path"),
            )
        ops = [LayerOpSpec(op=str(n["op"]), params=dict(n.get("params", {}))) for n in payload.get("ops", [])]
        return cls(
            weights=weights,
            ops=ops,
            axion_policy_text=str(payload.get("axion_policy_text", "")),
            quant_threshold=float(payload.get("quant_threshold", 0.5)),
            inject_faults=dict(payload.get("inject_faults", {})),
        )


def _alloc_register_pool() -> list[int]:
    # User general-purpose registers: skip R0 (zero), R2 (return), R75..R80 (reserved sys), R60..R62 (trap)
    return [r for r in range(3, 59)] + [r for r in range(63, 75)]


def compile_graph_to_builder(spec: TiscGraphSpec) -> TiscProgramBuilder:
    """Compile a TiscGraphSpec into a TiscProgramBuilder (honoring inject_faults for testing)."""
    b = TiscProgramBuilder()
    b.axion_policy_text = spec.axion_policy_text
    faults = spec.inject_faults

    # Fixed scratch registers
    R_SYM = 3
    R_SHP = 4
    R_ZERO = 5
    R_ONE = 6
    R_THR = 7
    R_CHK = 8
    R_AX = 9
    R_POS = 10
    R_IDX = 11
    R_BEST_IDX = 12
    R_BEST_VAL = 13
    R_CUR_VAL = 14
    R_CMP = 15
    R_VOCAB = 16
    R_W = 17
    R_TMP_T = 18

    pool = [r for r in _alloc_register_pool() if r > 18]
    var_regs: dict[str, int] = {}

    def reg_for(name: str) -> int:
        if name not in var_regs:
            if not pool:
                # Reclaim oldest non-pinned tensor variable deterministically if very deep graph
                raise ValueError(f"register pool exhausted assigning '{name}'")
            var_regs[name] = pool.pop(0)
        return var_regs[name]

    b.load_int(R_ZERO, 0)
    b.load_int(R_ONE, 1)
    b.load_float(R_THR, spec.quant_threshold)

    fail_jumps: list[int] = []

    def emit_checked_load(dst_reg: int, weight_name: str, expected_shape: list[int], is_first_matmul: bool = False) -> None:
        ws = spec.weights[weight_name]
        b.load_symbol(R_SYM, ws.canon_hash)

        if faults.get("chkshape_before_load") and is_first_matmul:
            b.load_shape(R_SHP, expected_shape)
            b.emit(OP_CHK_SHAPE, R_CHK, dst_reg, R_SHP)

        if faults.get("axverify_before_load") and is_first_matmul:
            b.emit(OP_AX_VERIFY, R_AX, dst_reg, 0)

        if not (faults.get("omit_weight_load") and is_first_matmul):
            b.emit(OP_TLOAD_HASH, dst_reg, R_SYM, 0)

        shp_to_use = list(expected_shape)
        if faults.get("wrong_weight_shape") and is_first_matmul and len(shp_to_use) == 2:
            if shp_to_use[0] != shp_to_use[1]:
                shp_to_use = [shp_to_use[1], shp_to_use[0]]
            else:
                shp_to_use = [shp_to_use[0], shp_to_use[1] + 1]

        if not (faults.get("omit_chkshape") and is_first_matmul):
            b.load_shape(R_SHP, shp_to_use)
            b.emit(OP_CHK_SHAPE, R_CHK, dst_reg, R_SHP)
            fail_jumps.append(b.emit(OP_JUMP_IF_ZERO, 0, R_CHK, 0))

        if not (faults.get("omit_axverify") and is_first_matmul):
            b.emit(OP_AX_VERIFY, R_AX, dst_reg, 0)

    seen_first_matmul = False
    for node in spec.ops:
        op = node.op
        p = node.params
        if op == "load_row0":
            wname = p["weight"]
            eshape = [int(d) for d in p["expected_shape"]]
            out_reg = reg_for(p["out"])
            emit_checked_load(R_TMP_T, wname, eshape)
            b.emit(OP_GATHER, out_reg, R_TMP_T, pack_reg_pair(R_ZERO, R_ZERO))
        elif op == "embed":
            r_table = reg_for("__embed_table")
            r_canvas = reg_for("__embed_canvas")
            r_x = reg_for(p["out"])
            r_vec = reg_for("__embed_vec")
            emit_checked_load(r_table, p["table"], [int(d) for d in p["table_shape"]])
            emit_checked_load(r_canvas, p["canvas"], [int(d) for d in p["canvas_shape"]])
            b.emit(OP_MOV, r_x, r_canvas, 0)
            for pos, tok in enumerate(p["tokens"]):
                b.load_int(R_IDX, int(tok))
                b.load_int(R_POS, pos)
                b.emit(OP_EMBED, r_vec, r_table, R_IDX)
                b.emit(OP_SCATTER, r_x, r_x, pack_reg_pair(R_POS, r_vec))
        elif op == "rmsnorm":
            b.emit(OP_TRMSNORM, reg_for(p["out"]), reg_for(p["x"]), reg_for(p["rms_w"]))
        elif op == "tquant":
            thr = float(p.get("threshold", spec.quant_threshold))
            if thr != spec.quant_threshold:
                b.load_float(R_THR, thr)
            b.emit(OP_TQUANT, reg_for(p["out"]), reg_for(p["x"]), R_THR)
        elif op == "linear":
            is_first = not seen_first_matmul
            seen_first_matmul = True
            eshape = [int(d) for d in p["expected_shape"]]
            emit_checked_load(R_W, p["weight"], eshape, is_first_matmul=is_first)
            if faults.get("disallowed_opcode") and is_first:
                b.emit(OP_TRAP, 0, 0, 0)
            b.emit(OP_TMATMUL, reg_for(p["out"]), reg_for(p["x"]), R_W)
        elif op == "rope":
            b.load_int(R_POS, int(p.get("pos", 0)))
            b.emit(OP_TROPE, reg_for(p["out"]), reg_for(p["x"]), R_POS)
        elif op == "tattn":
            b.emit(OP_TATTN, reg_for(p["out"]), reg_for(p["q"]), pack_reg_pair(reg_for(p["k"]), reg_for(p["v"])))
        elif op == "silu":
            b.emit(OP_TSILU, reg_for(p["out"]), reg_for(p["x"]), 0)
        elif op == "add":
            b.emit(OP_TVEC_ADD, reg_for(p["out"]), reg_for(p["lhs"]), reg_for(p["rhs"]))
        elif op == "sub":
            b.emit(OP_TVEC_SUB, reg_for(p["out"]), reg_for(p["lhs"]), reg_for(p["rhs"]))
        elif op == "mul":
            b.emit(OP_TVEC_MUL, reg_for(p["out"]), reg_for(p["lhs"]), reg_for(p["rhs"]))
        elif op == "gather":
            b.load_int(R_POS, int(p["index"]))
            b.load_int(R_IDX, int(p.get("axis", 0)))
            b.emit(OP_GATHER, reg_for(p["out"]), reg_for(p["x"]), pack_reg_pair(R_POS, R_IDX))
        elif op == "argmax":
            vocab_size = int(p["vocab_size"])
            out_reg = int(p.get("out_reg", 2))
            r_logits = reg_for(p["x"])
            b.load_int(R_BEST_IDX, 0)
            b.emit(OP_TGET, R_BEST_VAL, r_logits, R_BEST_IDX)
            b.load_int(R_IDX, 1)
            b.load_int(R_VOCAB, vocab_size)
            loop_pc = b.pc()
            b.emit(OP_GREATER, R_CMP, R_VOCAB, R_IDX)
            end_jump = b.emit(OP_JUMP_IF_ZERO, 0, R_CMP, 0)
            b.emit(OP_TGET, R_CUR_VAL, r_logits, R_IDX)
            b.emit(OP_GREATER, R_CMP, R_CUR_VAL, R_BEST_VAL)
            skip_jump = b.emit(OP_JUMP_IF_ZERO, 0, R_CMP, 0)
            b.emit(OP_MOV, R_BEST_VAL, R_CUR_VAL, 0)
            b.emit(OP_MOV, R_BEST_IDX, R_IDX, 0)
            b.patch_a(skip_jump, b.pc())
            b.emit(OP_ADD, R_IDX, R_IDX, R_ONE)
            b.emit(OP_JUMP, loop_pc, 0, 0)
            b.patch_a(end_jump, b.pc())
            b.emit(OP_MOV, out_reg, R_BEST_IDX, 0)
            b.emit(OP_PRINT, out_reg, 0, 0)
        elif op == "return_reg":
            src = reg_for(p["src"]) if "src" in p else int(p["reg"])
            b.emit(OP_MOV, int(p.get("out_reg", 2)), src, 0)
            b.emit(OP_PRINT, int(p.get("out_reg", 2)), 0, 0)
        else:
            raise ValueError(f"unsupported graph node op: {op}")

    done_jump = b.emit(OP_JUMP, 0, 0, 0)

    if fail_jumps:
        fail_pc = b.pc()
        for fj in fail_jumps:
            b.patch_a(fj, fail_pc)
        b.load_int(60, 0)
        b.load_int(61, 1)
        b.emit(OP_DIV, 62, 61, 60)

    halt_pc = b.pc()
    b.patch_a(done_jump, halt_pc)

    if faults.get("oob_jump"):
        b.emit(OP_JUMP, 999999, 0, 0)

    if not faults.get("omit_halt"):
        b.emit(OP_HALT, 0, 0, 0)
    else:
        b.emit(OP_NOP, 0, 0, 0)

    if faults.get("trailing_after_halt"):
        b.emit(OP_NOP, 0, 0, 0)

    return b


class McpToolSession:
    """Client over ``t81 mcp serve`` supporting both persistent ``with`` sessions and batch calls."""

    def __init__(self, t81_bin: Path, root: Path, env: dict[str, str] | None = None) -> None:
        self.t81_bin = Path(t81_bin)
        self.root = Path(root)
        self.env = env
        self._proc: subprocess.Popen[str] | None = None
        self._rid: int = 0

    def __enter__(self) -> McpToolSession:
        run_env = os.environ.copy()
        if self.env:
            run_env.update(self.env)
        self._proc = subprocess.Popen(
            [str(self.t81_bin), "mcp", "serve", "--root", str(self.root)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            env=run_env,
        )
        self._rid = 1
        assert self._proc.stdin is not None and self._proc.stdout is not None
        self._proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}) + "\n")
        self._proc.stdin.flush()
        _ = self._proc.stdout.readline()
        return self

    def __exit__(self, *_: Any) -> None:
        if self._proc is not None:
            for stream in (self._proc.stdin, self._proc.stdout, self._proc.stderr):
                if stream is not None:
                    stream.close()
            self._proc.wait(timeout=5)
            self._proc = None

    def call_batch(self, calls: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
        if self._proc is not None:
            assert self._proc.stdin is not None and self._proc.stdout is not None
            out: list[dict[str, Any]] = []
            for tool_name, arguments in calls:
                self._rid += 1
                req = {
                    "jsonrpc": "2.0",
                    "id": self._rid,
                    "method": "tools/call",
                    "params": {"name": tool_name, "arguments": arguments},
                }
                self._proc.stdin.write(json.dumps(req) + "\n")
                self._proc.stdin.flush()
                line = self._proc.stdout.readline()
                if not line:
                    raise RuntimeError("t81 mcp serve closed stdout unexpectedly")
                resp = json.loads(line)
                if "error" in resp:
                    out.append({"ok": False, "rpc_error": resp["error"]})
                else:
                    out.append(resp["result"]["structured"])
            return out

        reqs: list[dict[str, Any]] = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}]
        for idx, (tool_name, arguments) in enumerate(calls, start=2):
            reqs.append({
                "jsonrpc": "2.0",
                "id": idx,
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": arguments},
            })
        payload = "".join(json.dumps(r) + "\n" for r in reqs)
        run_env = os.environ.copy()
        if self.env:
            run_env.update(self.env)
        proc = subprocess.run(
            [str(self.t81_bin), "mcp", "serve", "--root", str(self.root)],
            input=payload,
            capture_output=True,
            text=True,
            env=run_env,
            timeout=15,
            check=True,
        )
        responses = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        out = []
        for resp in responses[1:]:
            if "error" in resp:
                out.append({"ok": False, "rpc_error": resp["error"]})
            else:
                out.append(resp["result"]["structured"])
        return out

    def call_one(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return self.call_batch([(tool_name, arguments)])[0]


def _inspect_sbdr1t2d_shape(path: Path) -> list[int] | None:
    if not path.is_file():
        return None
    raw = path.read_bytes()
    if len(raw) >= 24 and raw[:8] == b"SBDR1T2D":
        k_dim, n_dim = struct.unpack_from("<QQ", raw, 8)
        return [int(k_dim), int(n_dim)]
    return None


def _run_with_relocated_jumps(
    insns: list[TiscInsn],
    transform: Any,
) -> list[TiscInsn]:
    """Run an instruction transformation while preserving all jump target PCs."""
    tagged: list[tuple[int | None, TiscInsn]] = [(idx, insn) for idx, insn in enumerate(insns)]
    transformed: list[tuple[int | None, TiscInsn]] = transform(tagged)
    old_to_new: dict[int, int] = {}
    for new_idx, (orig_idx, _) in enumerate(transformed):
        if orig_idx is not None and orig_idx not in old_to_new:
            old_to_new[orig_idx] = new_idx
    # For any deleted original PC, map forward to the next surviving original instruction
    n_orig = len(insns)
    fallback = len(transformed) - 1
    for old_idx in range(n_orig - 1, -1, -1):
        if old_idx in old_to_new:
            fallback = old_to_new[old_idx]
        else:
            old_to_new[old_idx] = max(0, fallback)
    out: list[TiscInsn] = []
    for _, insn in transformed:
        cloned = TiscInsn(insn.opcode, insn.a, insn.b, insn.c, insn.lit_kind)
        if cloned.opcode in JUMP_OPCODES and 0 <= cloned.a < n_orig:
            cloned.a = old_to_new[cloned.a]
        out.append(cloned)
    return out


def _repair_builder_for_verdict(
    prog: TiscProgramBuilder,
    verdict: str,
    spec: TiscGraphSpec | None = None,
    trap_info: dict[str, Any] | None = None,
) -> tuple[TiscProgramBuilder, str] | None:
    """Repair a TiscProgramBuilder in response to a static or VM runtime fault."""
    fixed = prog.clone()

    if verdict == "REJECT_EMPTY_PROGRAM":
        if spec is not None:
            fixed = compile_graph_to_builder(spec)
        else:
            fixed.load_int(2, 0)
            fixed.emit(OP_HALT, 0, 0, 0)
        return fixed, "populated empty TISC subgraph with valid instructions and Halt"

    if verdict == "REJECT_MISSING_HALT":
        fixed.emit(OP_HALT, 0, 0, 0)
        return fixed, "appended missing OP_HALT terminator"

    if verdict == "REJECT_TRAILING_CODE_AFTER_HALT":
        def _move_halt_to_end(tagged: list[tuple[int | None, TiscInsn]]) -> list[tuple[int | None, TiscInsn]]:
            kept = [(oi, insn) for oi, insn in tagged if insn.opcode != OP_HALT]
            halt_orig = next((oi for oi, insn in tagged if insn.opcode == OP_HALT), None)
            kept.append((halt_orig, TiscInsn(OP_HALT, 0, 0, 0, LIT_INT)))
            return kept

        fixed.insns = _run_with_relocated_jumps(fixed.insns, _move_halt_to_end)
        for insn in fixed.insns:
            if insn.opcode in JUMP_OPCODES and (insn.a < 0 or insn.a >= len(fixed.insns)):
                insn.a = len(fixed.insns) - 1
        return fixed, "relocated OP_HALT to terminal instruction and preserved jump targets"

    if verdict == "REJECT_DISALLOWED_OPCODE":
        fixed.insns = [
            TiscInsn(OP_NOP, 0, 0, 0, LIT_INT)
            if insn.opcode not in VERIFY_SAFE_OPCODES
            else insn
            for insn in fixed.insns
        ]
        return fixed, "replaced disallowed opcode(s) with deterministic OP_NOP"

    if verdict == "REJECT_JUMP_OUT_OF_BOUNDS":
        halt_idx = next((i for i, insn in enumerate(fixed.insns) if insn.opcode == OP_HALT), None)
        if halt_idx is None:
            halt_idx = len(fixed.insns)
            fixed.emit(OP_HALT, 0, 0, 0)
        for insn in fixed.insns:
            if insn.opcode in JUMP_OPCODES and (insn.a < 0 or insn.a >= len(fixed.insns)):
                insn.a = max(0, halt_idx)
        return fixed, "clamped out-of-bounds jump target(s) to valid program PC"

    if verdict in {"REJECT_SHAPE_BEFORE_LOAD", "REJECT_POLICY_BEFORE_LOAD"}:
        all_loaded = {insn.a for insn in fixed.insns if insn.opcode in LOAD_OPCODES}

        def _reorder_guards(tagged: list[tuple[int | None, TiscInsn]]) -> list[tuple[int | None, TiscInsn]]:
            loaded_regs: set[int] = set()
            repaired: list[tuple[int | None, TiscInsn]] = []
            pending_checks: dict[int, list[tuple[int | None, TiscInsn]]] = {}
            last_sym_reg: int | None = None
            for oi, insn in tagged:
                if insn.opcode == OP_LOAD_IMM and insn.lit_kind == LIT_SYMBOL_HANDLE:
                    last_sym_reg = insn.a
                if insn.opcode in LOAD_OPCODES:
                    loaded_regs.add(insn.a)
                    repaired.append((oi, insn))
                    if insn.a in pending_checks:
                        repaired.extend(pending_checks.pop(insn.a))
                elif insn.opcode == OP_CHK_SHAPE and insn.b not in loaded_regs:
                    if insn.b not in all_loaded and last_sym_reg is not None:
                        if (
                            repaired
                            and repaired[-1][1].opcode == OP_LOAD_IMM
                            and repaired[-1][1].lit_kind == LIT_SHAPE_HANDLE
                            and repaired[-1][1].a == insn.c
                        ):
                            shp_load = repaired.pop()
                            repaired.append((None, TiscInsn(OP_TLOAD_HASH, insn.b, last_sym_reg, 0, LIT_INT)))
                            repaired.append(shp_load)
                        else:
                            repaired.append((None, TiscInsn(OP_TLOAD_HASH, insn.b, last_sym_reg, 0, LIT_INT)))
                        loaded_regs.add(insn.b)
                        all_loaded.add(insn.b)
                        repaired.append((oi, insn))
                    else:
                        if (
                            repaired
                            and repaired[-1][1].opcode == OP_LOAD_IMM
                            and repaired[-1][1].lit_kind == LIT_SHAPE_HANDLE
                            and repaired[-1][1].a == insn.c
                        ):
                            pending_checks.setdefault(insn.b, []).append(repaired.pop())
                        pending_checks.setdefault(insn.b, []).append((oi, insn))
                elif insn.opcode == OP_AX_VERIFY and insn.b not in loaded_regs:
                    if insn.b not in all_loaded and last_sym_reg is not None:
                        repaired.append((None, TiscInsn(OP_TLOAD_HASH, insn.b, last_sym_reg, 0, LIT_INT)))
                        loaded_regs.add(insn.b)
                        all_loaded.add(insn.b)
                        repaired.append((oi, insn))
                    else:
                        pending_checks.setdefault(insn.b, []).append((oi, insn))
                else:
                    repaired.append((oi, insn))
            return repaired

        fixed.insns = _run_with_relocated_jumps(fixed.insns, _reorder_guards)
        return fixed, f"reordered/inserted weight load + ChkShape/AxVerify guards ({verdict})"

    if verdict == "REJECT_UNCHECKED_SHAPE":
        inserted_flag = False

        def _insert_chkshape(tagged: list[tuple[int | None, TiscInsn]]) -> list[tuple[int | None, TiscInsn]]:
            nonlocal inserted_flag
            loaded: set[int] = set()
            shaped: set[int] = set()
            out: list[tuple[int | None, TiscInsn]] = []
            for oi, insn in tagged:
                if insn.opcode in LOAD_OPCODES:
                    loaded.add(insn.a)
                elif insn.opcode == OP_CHK_SHAPE and insn.b in loaded:
                    shaped.add(insn.b)
                elif insn.opcode in MATMUL_OPCODES and insn.c in loaded and insn.c not in shaped and not inserted_flag:
                    sym_idx = None
                    for _, prev in reversed(out):
                        if prev.opcode == OP_TLOAD_HASH and prev.a == insn.c:
                            for _, prev2 in reversed(out):
                                if prev2.opcode == OP_LOAD_IMM and prev2.lit_kind == LIT_SYMBOL_HANDLE and prev2.a == prev.b:
                                    sym_idx = prev2.b
                                    break
                            break
                    inferred_shape = [1, 1]
                    if spec is not None and sym_idx is not None and 1 <= sym_idx <= len(fixed.symbol_pool):
                        h = fixed.symbol_pool[sym_idx - 1]
                        for ws in spec.weights.values():
                            if ws.canon_hash == h:
                                inferred_shape = list(ws.shape)
                                break
                    shp_id = fixed.intern_shape(inferred_shape)
                    out.append((None, TiscInsn(OP_LOAD_IMM, 4, shp_id, 0, LIT_SHAPE_HANDLE)))
                    out.append((None, TiscInsn(OP_CHK_SHAPE, 8, insn.c, 4, LIT_INT)))
                    shaped.add(insn.c)
                    inserted_flag = True
                out.append((oi, insn))
            return out

        new_insns = _run_with_relocated_jumps(fixed.insns, _insert_chkshape)
        if inserted_flag:
            fixed.insns = new_insns
            return fixed, "inserted LoadShape + ChkShape guard before TMatMul"

    if verdict == "REJECT_UNVERIFIED_POLICY":
        inserted_ax = False

        def _insert_axverify(tagged: list[tuple[int | None, TiscInsn]]) -> list[tuple[int | None, TiscInsn]]:
            nonlocal inserted_ax
            loaded: set[int] = set()
            verified: set[int] = set()
            out: list[tuple[int | None, TiscInsn]] = []
            for oi, insn in tagged:
                if insn.opcode in LOAD_OPCODES:
                    loaded.add(insn.a)
                elif insn.opcode == OP_AX_VERIFY and insn.b in loaded:
                    verified.add(insn.b)
                elif insn.opcode in MATMUL_OPCODES and insn.c in loaded and insn.c not in verified and not inserted_ax:
                    out.append((None, TiscInsn(OP_AX_VERIFY, 9, insn.c, 0, LIT_INT)))
                    verified.add(insn.c)
                    inserted_ax = True
                out.append((oi, insn))
            return out

        new_insns = _run_with_relocated_jumps(fixed.insns, _insert_axverify)
        if inserted_ax:
            fixed.insns = new_insns
            return fixed, "inserted AxVerify policy guard before TMatMul"

    if verdict == "REJECT_UNLOADED_WEIGHT":
        repaired_load = False

        def _insert_load(tagged: list[tuple[int | None, TiscInsn]]) -> list[tuple[int | None, TiscInsn]]:
            nonlocal repaired_load
            loaded: set[int] = set()
            out: list[tuple[int | None, TiscInsn]] = []
            last_sym_reg: int | None = None
            for oi, insn in tagged:
                if insn.opcode == OP_LOAD_IMM and insn.lit_kind == LIT_SYMBOL_HANDLE:
                    last_sym_reg = insn.a
                if insn.opcode in LOAD_OPCODES:
                    loaded.add(insn.a)
                elif (
                    insn.opcode in MATMUL_OPCODES
                    and insn.c not in loaded
                    and last_sym_reg is not None
                    and not repaired_load
                ):
                    out.append((None, TiscInsn(OP_TLOAD_HASH, insn.c, last_sym_reg, 0, LIT_INT)))
                    loaded.add(insn.c)
                    repaired_load = True
                out.append((oi, insn))
            return out

        new_insns = _run_with_relocated_jumps(fixed.insns, _insert_load)
        if repaired_load:
            fixed.insns = new_insns
            return fixed, "inserted missing TLoadHash weight load before ChkShape/TMatMul"
        if spec is not None:
            fixed = compile_graph_to_builder(
                TiscGraphSpec(
                    weights=spec.weights,
                    ops=spec.ops,
                    axion_policy_text=spec.axion_policy_text,
                    quant_threshold=spec.quant_threshold,
                    inject_faults={},
                )
            )
            return fixed, "re-emitted weight load + ChkShape + AxVerify sequence from graph spec"

    # Runtime traps from T81VM dry-run
    if verdict in {"ShapeFault", "Trap:ShapeFault", "DivisionFault", "Trap:DivisionFault"}:
        # Repair shape_pool entries against ground-truth specs or SBDR1T2D shard headers
        changed_shapes: list[str] = []
        sym_to_actual_shape: dict[str, list[int]] = {}
        if spec is not None:
            for ws in spec.weights.values():
                actual = _inspect_sbdr1t2d_shape(Path(ws.shard_path)) if ws.shard_path else None
                sym_to_actual_shape[ws.canon_hash] = actual or list(ws.shape)
        # Inspect TLoadHash -> LoadShape pairs
        reg_sym: dict[int, str] = {}
        last_loaded_reg: dict[int, str] = {}
        for insn in fixed.insns:
            if insn.opcode == OP_LOAD_IMM and insn.lit_kind == LIT_SYMBOL_HANDLE:
                if 1 <= insn.b <= len(fixed.symbol_pool):
                    reg_sym[insn.a] = fixed.symbol_pool[insn.b - 1]
            elif insn.opcode == OP_TLOAD_HASH and insn.b in reg_sym:
                last_loaded_reg[insn.a] = reg_sym[insn.b]
            elif insn.opcode == OP_LOAD_IMM and insn.lit_kind == LIT_SHAPE_HANDLE:
                reg_sym[insn.a] = f"__SHAPE_{insn.b}"
            elif insn.opcode == OP_CHK_SHAPE and insn.b in last_loaded_reg and insn.c in reg_sym:
                h = last_loaded_reg[insn.b]
                shp_tag = reg_sym[insn.c]
                if shp_tag.startswith("__SHAPE_") and h in sym_to_actual_shape:
                    shp_idx = int(shp_tag.split("_")[-1])
                    expected_actual = sym_to_actual_shape[h]
                    if 1 <= shp_idx <= len(fixed.shape_pool) and fixed.shape_pool[shp_idx - 1] != expected_actual:
                        old_shp = list(fixed.shape_pool[shp_idx - 1])
                        fixed.shape_pool[shp_idx - 1] = list(expected_actual)
                        changed_shapes.append(f"shape_pool[{shp_idx}] {old_shp}->{expected_actual}")
        if changed_shapes:
            fixed._rebuild_caches()
            return fixed, f"repaired {verdict} via SBDR1T2D/spec dimensions: " + ", ".join(changed_shapes)

    if verdict in {"DivZero", "ArithmeticFault"}:
        if trap_info and spec is not None and spec.inject_faults:
            clean_spec = TiscGraphSpec(
                weights=spec.weights,
                ops=spec.ops,
                axion_policy_text=spec.axion_policy_text,
                quant_threshold=spec.quant_threshold,
                inject_faults={},
            )
            return compile_graph_to_builder(clean_spec), "recompiled clean graph after runtime trap"

    return None


@dataclass
class CompileVerifyResult:
    ok: bool
    program_bytes: bytes
    program_hex: str
    program_sha3_512: str
    verify_verdict: str
    instruction_count: int
    matmul_count: int
    repair_history: list[dict[str, Any]]
    vm_dry_run: dict[str, Any]
    final_error: str = ""


class TiscGraphCompiler:
    """Closed-loop compiler driving t81.verify_subgraph + T81VM dry-run repair."""

    def __init__(self, t81_bin: Path | None = None) -> None:
        self.t81_bin = Path(t81_bin) if t81_bin is not None else default_t81_bin()

    def compile_and_verify(
        self,
        spec: TiscGraphSpec | None = None,
        initial_program: TiscProgramBuilder | None = None,
        *,
        workspace_root: Path | None = None,
        policy_path: Path | None = None,
        canonfs_root: Path | None = None,
        dry_run: bool = True,
        verify_determinism: bool = True,
        max_iters: int = 12,
    ) -> CompileVerifyResult:
        if spec is None and initial_program is None:
            raise ValueError("must provide spec or initial_program")

        prog = initial_program.clone() if initial_program is not None else compile_graph_to_builder(spec)  # type: ignore[arg-type]
        repair_history: list[dict[str, Any]] = []
        last_verify: dict[str, Any] = {}
        last_dry_run: dict[str, Any] = {}

        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(workspace_root) if workspace_root is not None else Path(tmp_dir)
            mcp = McpToolSession(self.t81_bin, root)
            active_policy = policy_path
            if active_policy is None and dry_run:
                active_policy = Path(tmp_dir) / "ephemeral_compile.apl"
                if workspace_root is not None:
                    # Keep policy inside MCP root when workspace_root is supplied
                    active_policy = root / ".tisc_codegen_tmp.apl"
                hashes = sorted({w.canon_hash for w in (spec.weights.values() if spec else []) if w.canon_hash})
                if not hashes:
                    hashes_clause = ""
                else:
                    quoted = " ".join(f'"{h}"' for h in hashes)
                    hashes_clause = f"  (allowed-tensor-hashes [{quoted}])\n"
                active_policy.write_text(f"(policy\n  (tier 6)\n{hashes_clause})\n", encoding="utf-8")

            try:
                for iteration in range(1, max_iters + 1):
                    prog_bytes = prog.serialize_archive()
                    prog_hex = prog_bytes.hex()
                    prog_sha = sha3_512_hex(prog_bytes)

                    last_verify = mcp.call_one("t81.verify_subgraph", {"bytecode_hex": prog_hex})
                    verdict = str(last_verify.get("verdict", "REJECT_UNKNOWN"))

                    if not last_verify.get("ok"):
                        repaired = _repair_builder_for_verdict(prog, verdict, spec=spec)
                        repair_history.append({
                            "iteration": iteration,
                            "stage": "verify_subgraph",
                            "fault_code": "ERR_VM_VERIFY_FAILED",
                            "verdict": verdict,
                            "program_sha3_512": prog_sha,
                            "repair_applied": repaired[1] if repaired else None,
                        })
                        if repaired is None:
                            return CompileVerifyResult(
                                ok=False,
                                program_bytes=prog_bytes,
                                program_hex=prog_hex,
                                program_sha3_512=prog_sha,
                                verify_verdict=verdict,
                                instruction_count=int(last_verify.get("instruction_count", len(prog.insns))),
                                matmul_count=int(last_verify.get("matmul_count", 0)),
                                repair_history=repair_history,
                                vm_dry_run={},
                                final_error=f"unrecoverable verify_subgraph fault: {verdict}",
                            )
                        prog = repaired[0]
                        continue

                    if not dry_run:
                        repair_history.append({
                            "iteration": iteration,
                            "stage": "verify_subgraph",
                            "fault_code": None,
                            "verdict": verdict,
                            "program_sha3_512": prog_sha,
                            "repair_applied": None,
                        })
                        return CompileVerifyResult(
                            ok=True,
                            program_bytes=prog_bytes,
                            program_hex=prog_hex,
                            program_sha3_512=prog_sha,
                            verify_verdict=verdict,
                            instruction_count=int(last_verify.get("instruction_count", len(prog.insns))),
                            matmul_count=int(last_verify.get("matmul_count", 0)),
                            repair_history=repair_history,
                            vm_dry_run={},
                        )

                    # Stage B: T81VM dry-run via t81.run_subgraph inside t81 mcp serve
                    run_args: dict[str, Any] = {
                        "bytecode_hex": prog_hex,
                        "policy_path": str(active_policy),
                    }
                    if canonfs_root is not None:
                        run_args["canonfs_root"] = str(canonfs_root)
                    mcp_run = mcp.call_one("t81.run_subgraph", run_args)
                    last_dry_run = dict(mcp_run)

                    if not mcp_run.get("ok") or not mcp_run.get("executed") or int(mcp_run.get("dualrail_fallback_count", 0)) != 0:
                        trap_name = str(mcp_run.get("trap_name") or mcp_run.get("trap") or mcp_run.get("verdict") or "ERR_VM_TRAP")
                        repaired = _repair_builder_for_verdict(prog, trap_name, spec=spec, trap_info=mcp_run)
                        repair_history.append({
                            "iteration": iteration,
                            "stage": "run_subgraph",
                            "fault_code": trap_name,
                            "verdict": str(mcp_run.get("last_axion_reason", trap_name)),
                            "program_sha3_512": prog_sha,
                            "repair_applied": repaired[1] if repaired else None,
                        })
                        if repaired is None:
                            return CompileVerifyResult(
                                ok=False,
                                program_bytes=prog_bytes,
                                program_hex=prog_hex,
                                program_sha3_512=prog_sha,
                                verify_verdict=verdict,
                                instruction_count=int(last_verify.get("instruction_count", len(prog.insns))),
                                matmul_count=int(last_verify.get("matmul_count", 0)),
                                repair_history=repair_history,
                                vm_dry_run=last_dry_run,
                                final_error=f"T81VM dry-run failed ({trap_name}): {mcp_run.get('last_axion_reason', '')}",
                            )
                        prog = repaired[0]
                        continue

                    # Optional dual-run SHA3-512 determinism verification via t81 vm run
                    if verify_determinism:
                        tisc_tmp = Path(tmp_dir) / f"verify_{iteration}.tisc"
                        tisc_tmp.write_bytes(prog_bytes)
                        cmd = [
                            str(self.t81_bin),
                            "vm",
                            "run",
                            str(tisc_tmp),
                            "--policy",
                            str(active_policy),
                            "--verify-determinism",
                            "--json",
                        ]
                        if canonfs_root is not None:
                            cmd.extend(["--canonfs-root", str(canonfs_root)])
                        vm_proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
                        if vm_proc.returncode != 0:
                            try:
                                vm_err = json.loads(vm_proc.stdout)
                            except Exception:
                                vm_err = {"trap": f"EXIT_{vm_proc.returncode}", "stderr": vm_proc.stderr}
                            trap_name = str(vm_err.get("trap", f"EXIT_{vm_proc.returncode}"))
                            repair_history.append({
                                "iteration": iteration,
                                "stage": "vm_run_determinism",
                                "fault_code": trap_name,
                                "verdict": trap_name,
                                "program_sha3_512": prog_sha,
                                "repair_applied": None,
                            })
                            return CompileVerifyResult(
                                ok=False,
                                program_bytes=prog_bytes,
                                program_hex=prog_hex,
                                program_sha3_512=prog_sha,
                                verify_verdict=verdict,
                                instruction_count=int(last_verify.get("instruction_count", len(prog.insns))),
                                matmul_count=int(last_verify.get("matmul_count", 0)),
                                repair_history=repair_history,
                                vm_dry_run=vm_err,
                                final_error=f"t81 vm run failed: {trap_name}",
                            )
                        vm_det = json.loads(vm_proc.stdout)
                        last_dry_run["execution_sha3_512"] = vm_det["execution_sha3_512"]
                        last_dry_run["repeat_execution_sha3_512"] = vm_det["repeat_execution_sha3_512"]
                        last_dry_run["repeat_sha3_identical"] = vm_det["repeat_sha3_identical"]
                        if not vm_det.get("repeat_sha3_identical"):
                            return CompileVerifyResult(
                                ok=False,
                                program_bytes=prog_bytes,
                                program_hex=prog_hex,
                                program_sha3_512=prog_sha,
                                verify_verdict=verdict,
                                instruction_count=int(last_verify.get("instruction_count", len(prog.insns))),
                                matmul_count=int(last_verify.get("matmul_count", 0)),
                                repair_history=repair_history,
                                vm_dry_run=last_dry_run,
                                final_error="repeat_sha3_identical was false",
                            )

                    repair_history.append({
                        "iteration": iteration,
                        "stage": "verified_and_dry_run_ok",
                        "fault_code": None,
                        "verdict": verdict,
                        "program_sha3_512": prog_sha,
                        "repair_applied": None,
                    })
                    return CompileVerifyResult(
                        ok=True,
                        program_bytes=prog_bytes,
                        program_hex=prog_hex,
                        program_sha3_512=prog_sha,
                        verify_verdict=verdict,
                        instruction_count=int(last_verify.get("instruction_count", len(prog.insns))),
                        matmul_count=int(last_verify.get("matmul_count", 0)),
                        repair_history=repair_history,
                        vm_dry_run=last_dry_run,
                    )

                prog_bytes = prog.serialize_archive()
                return CompileVerifyResult(
                    ok=False,
                    program_bytes=prog_bytes,
                    program_hex=prog_bytes.hex(),
                    program_sha3_512=sha3_512_hex(prog_bytes),
                    verify_verdict=str(last_verify.get("verdict", "REJECT_MAX_ITERS")),
                    instruction_count=len(prog.insns),
                    matmul_count=int(last_verify.get("matmul_count", 0)),
                    repair_history=repair_history,
                    vm_dry_run=last_dry_run,
                    final_error=f"exceeded max_iters={max_iters}",
                )
            finally:
                if workspace_root is not None and policy_path is None and active_policy and active_policy.exists():
                    active_policy.unlink(missing_ok=True)


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Compile and verify a TISC graph JSON spec.")
    parser.add_argument("--spec", type=Path, required=True, help="Path to JSON TiscGraphSpec")
    parser.add_argument("--out", type=Path, required=True, help="Output .tisc artifact path")
    parser.add_argument("--canonfs-root", type=Path, default=None)
    parser.add_argument("--policy", type=Path, default=None)
    parser.add_argument("--t81-bin", type=Path, default=None)
    parser.add_argument("--no-dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    spec = TiscGraphSpec.from_dict(json.loads(args.spec.read_text(encoding="utf-8")))
    compiler = TiscGraphCompiler(t81_bin=args.t81_bin)
    res = compiler.compile_and_verify(
        spec,
        workspace_root=args.out.parent,
        policy_path=args.policy,
        canonfs_root=args.canonfs_root,
        dry_run=not args.no_dry_run,
    )
    if res.ok:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_bytes(res.program_bytes)
    payload = {
        "ok": res.ok,
        "verify_verdict": res.verify_verdict,
        "program_sha3_512": res.program_sha3_512,
        "instruction_count": res.instruction_count,
        "matmul_count": res.matmul_count,
        "repair_history": res.repair_history,
        "vm_dry_run": res.vm_dry_run,
        "final_error": res.final_error,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"ok={res.ok} verdict={res.verify_verdict} sha3={res.program_sha3_512[:16]}...")
    return 0 if res.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
