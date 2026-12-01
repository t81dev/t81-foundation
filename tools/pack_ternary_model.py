#!/usr/bin/env python3
"""Deterministic SBDR1T2D Ternary Model Packer for T81VM & CanonFS.

Converts {-1, 0, +1} or BitNet b1.58 safetensors / JSON checkpoints (or emits
and packs a deterministic synthetic BitNet b1.58 transformer checkpoint) into
SBDR1T2D binary shards with SHA3-512 manifests and imports them into CanonFS.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import re
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

SBDR2D_MAGIC = b"SBDR1T2D"


def sha3_512_hex(data: bytes) -> str:
    return hashlib.sha3_512(data).hexdigest()


def _safe_filename(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_") or "tensor"


def _bf16_to_float(raw_u16: int) -> float:
    return struct.unpack("<f", struct.pack("<I", raw_u16 << 16))[0]


def _unpack_tensor_values(dtype: str, raw: bytes) -> list[float]:
    if dtype == "F32":
        n = len(raw) // 4
        return list(struct.unpack(f"<{n}f", raw))
    if dtype == "F64":
        n = len(raw) // 8
        return [float(v) for v in struct.unpack(f"<{n}d", raw)]
    if dtype == "F16":
        n = len(raw) // 2
        return [float(v) for v in struct.unpack(f"<{n}e", raw)]
    if dtype == "BF16":
        n = len(raw) // 2
        return [_bf16_to_float(u) for u in struct.unpack(f"<{n}H", raw)]
    if dtype == "I8":
        n = len(raw)
        return [float(v) for v in struct.unpack(f"<{n}b", raw)]
    if dtype == "U8":
        n = len(raw)
        return [float(v) for v in struct.unpack(f"<{n}B", raw)]
    if dtype == "I16":
        n = len(raw) // 2
        return [float(v) for v in struct.unpack(f"<{n}h", raw)]
    if dtype == "I32":
        n = len(raw) // 4
        return [float(v) for v in struct.unpack(f"<{n}i", raw)]
    raise ValueError(f"unsupported safetensors dtype: {dtype}")


def parse_safetensors(path: Path) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    raw = path.read_bytes()
    if len(raw) < 8:
        raise ValueError(f"truncated safetensors file: {path}")
    header_len = struct.unpack("<Q", raw[:8])[0]
    if 8 + header_len > len(raw):
        raise ValueError(f"invalid safetensors header length in {path}")
    header = json.loads(raw[8 : 8 + header_len].decode("utf-8"))
    meta = header.pop("__metadata__", {})
    data_buf = raw[8 + header_len :]
    tensors: dict[str, dict[str, Any]] = {}
    for name, info in header.items():
        dtype = info["dtype"]
        shape = [int(d) for d in info["shape"]]
        start, end = [int(x) for x in info["data_offsets"]]
        if start < 0 or end > len(data_buf) or start > end:
            raise ValueError(f"invalid data_offsets for tensor {name}")
        values = _unpack_tensor_values(dtype, data_buf[start:end])
        tensors[name] = {"shape": shape, "dtype": dtype, "values": values}
    return tensors, meta


def write_safetensors(
    path: Path,
    tensors: dict[str, dict[str, Any]],
    metadata: dict[str, str] | None = None,
) -> None:
    header: dict[str, Any] = {}
    if metadata:
        header["__metadata__"] = {str(k): str(v) for k, v in metadata.items()}
    chunks: list[bytes] = []
    offset = 0
    for name in sorted(tensors.keys()):
        spec = tensors[name]
        shape = [int(d) for d in spec["shape"]]
        dtype = spec.get("dtype", "I8")
        vals = spec["values"]
        if dtype == "I8":
            blob = struct.pack(f"<{len(vals)}b", *(int(v) for v in vals))
        elif dtype == "F32":
            blob = struct.pack(f"<{len(vals)}f", *(float(v) for v in vals))
        else:
            raise ValueError(f"write_safetensors supports I8 or F32, got {dtype}")
        header[name] = {
            "dtype": dtype,
            "shape": shape,
            "data_offsets": [offset, offset + len(blob)],
        }
        chunks.append(blob)
        offset += len(blob)
    header_bytes = json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
    pad = (-len(header_bytes)) % 8
    header_bytes += b" " * pad
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        f.write(struct.pack("<Q", len(header_bytes)))
        f.write(header_bytes)
        for chunk in chunks:
            f.write(chunk)


def ternarize_absmean(
    values: list[float] | list[int],
    zero_threshold: float | None = None,
) -> tuple[list[int], dict[str, Any]]:
    if not values:
        return [], {"absmean_gamma": 0.0, "already_ternary": True}
    if all(v in (-1, 0, 1, -1.0, 0.0, 1.0) for v in values):
        trits = [int(v) for v in values]
        if zero_threshold is None:
            return trits, {"absmean_gamma": 1.0, "already_ternary": True}

    gamma = sum(abs(float(v)) for v in values) / float(len(values))
    if gamma < 1e-8:
        return [0] * len(values), {"absmean_gamma": gamma, "already_ternary": False}
    inv = 1.0 / gamma
    trits = []
    for v in values:
        scaled = float(v) * inv
        if zero_threshold is not None and abs(scaled) < zero_threshold:
            trits.append(0)
            continue
        q = int(math.floor(scaled + 0.5)) if scaled >= 0.0 else -int(math.floor(-scaled + 0.5))
        if q > 1:
            q = 1
        elif q < -1:
            q = -1
        trits.append(q)
    return trits, {"absmean_gamma": gamma, "already_ternary": False}


def pack_sbdr1t2d(K: int, N: int, values: list[int] | list[float]) -> tuple[bytes, dict[str, Any]]:
    if K <= 0 or N <= 0:
        raise ValueError(f"SBDR1T2D requires positive K, N; got ({K}, {N})")
    if len(values) != K * N:
        raise ValueError(f"SBDR1T2D expected {K * N} elements, got {len(values)}")

    W64 = (K + 63) // 64
    total_words = N * W64
    mask_words = (total_words + 63) // 64

    mask = [0] * mask_words
    payload_pairs: list[tuple[int, int]] = []
    nonzero_trits = 0

    for col in range(N):
        for w in range(W64):
            word_idx = col * W64 + w
            k_base = w * 64
            k_lim = min(K, k_base + 64)
            wp = 0
            wn = 0
            for bit_i, k in enumerate(range(k_base, k_lim)):
                v = values[k * N + col]
                if v == 1 or v == 1.0:
                    wp |= 1 << bit_i
                    nonzero_trits += 1
                elif v == -1 or v == -1.0:
                    wn |= 1 << bit_i
                    nonzero_trits += 1
                elif v != 0 and v != 0.0:
                    raise ValueError(f"non-ternary value {v} at ({k}, {col})")
            if wp & wn:
                raise AssertionError("Dual-Rail invariant violated (wp & wn != 0)")
            if wp or wn:
                mask[word_idx >> 6] |= 1 << (word_idx & 63)
                payload_pairs.append((wp, wn))

    header = bytearray(struct.pack("<8sQQ", SBDR2D_MAGIC, K, N))
    if mask_words:
        header.extend(struct.pack(f"<{mask_words}Q", *mask))
    for wp, wn in payload_pairs:
        header.extend(struct.pack("<QQ", wp, wn))
    blob = bytes(header)

    total_trits = K * N
    zero_trits = total_trits - nonzero_trits
    sparse128_eligible = False
    total_b128 = 0
    active_b128 = 0
    if W64 >= 2 and (W64 % 2) == 0:
        B128 = W64 // 2
        total_b128 = N * B128
        active_words_set = set()
        for wi, mw in enumerate(mask):
            tmp = mw
            while tmp:
                lsb = tmp & -tmp
                tz = lsb.bit_length() - 1
                active_words_set.add((wi << 6) + tz)
                tmp ^= lsb
        for col in range(N):
            for b in range(B128):
                w0 = col * W64 + 2 * b
                w1 = w0 + 1
                if w0 in active_words_set or w1 in active_words_set:
                    active_b128 += 1
        sparse128_eligible = (active_b128 * 2) <= total_b128

    stats = {
        "shape": [K, N],
        "total_trits": total_trits,
        "nonzero_trits": nonzero_trits,
        "zero_trits": zero_trits,
        "zero_trit_pct": round((100.0 * zero_trits / total_trits) if total_trits else 0.0, 2),
        "word64_total": total_words,
        "word64_active": len(payload_pairs),
        "word64_skipped": total_words - len(payload_pairs),
        "sparse128_eligible": sparse128_eligible,
        "sparse128_total_blocks": total_b128,
        "sparse128_active_blocks": active_b128,
        "sparse128_skipped_blocks": (total_b128 - active_b128) if sparse128_eligible else 0,
        "sbdr_bytes": len(blob),
        "sha3_512": sha3_512_hex(blob),
    }
    return blob, stats


def unpack_sbdr1t2d(blob: bytes) -> tuple[int, int, list[int]]:
    if len(blob) < 24 or blob[:8] != SBDR2D_MAGIC:
        raise ValueError("invalid SBDR1T2D magic or truncated header")
    K, N = struct.unpack("<QQ", blob[8:24])
    if K == 0 or N == 0:
        raise ValueError("SBDR1T2D K and N must be positive")
    W64 = (K + 63) // 64
    total_words = N * W64
    mask_words = (total_words + 63) // 64
    header_bytes = 24 + mask_words * 8
    if len(blob) < header_bytes:
        raise ValueError("SBDR1T2D truncated mask")
    mask = struct.unpack(f"<{mask_words}Q", blob[24:header_bytes]) if mask_words else ()
    out = [0] * (K * N)
    payload_off = header_bytes
    for wi, mw in enumerate(mask):
        bits = mw
        while bits:
            lsb = bits & -bits
            tz = lsb.bit_length() - 1
            word_idx = (wi << 6) + tz
            if word_idx >= total_words:
                raise ValueError("SBDR1T2D bitmap overflow")
            if payload_off + 16 > len(blob):
                raise ValueError("SBDR1T2D truncated payload")
            wp, wn = struct.unpack("<QQ", blob[payload_off : payload_off + 16])
            payload_off += 16
            if (wp & wn) != 0 or (wp | wn) == 0:
                raise ValueError("SBDR1T2D invalid Dual-Rail word pair")
            col = word_idx // W64
            k_base = (word_idx % W64) * 64
            k_lim = min(K, k_base + 64)
            for k in range(k_base, k_lim):
                bit = 1 << (k - k_base)
                if wp & bit:
                    out[k * N + col] = 1
                elif wn & bit:
                    out[k * N + col] = -1
            bits ^= lsb
    if payload_off != len(blob):
        raise ValueError("SBDR1T2D trailing payload bytes")
    return K, N, out


def _make_sparse128_ternary_matrix(
    K: int, N: int, target_sparsity: float, rng: random.Random, fill_density: float = 0.8
) -> list[int]:
    """Generate a [K, N] ternary matrix with block-128 zeros to exercise SBDR1T2D sparse128."""
    vals = [0] * (K * N)
    block_sz = 128 if (K % 128 == 0 and K >= 128) else K
    blocks_per_col = K // block_sz
    total_blocks = N * blocks_per_col
    # Ensure <= 50% active blocks when target_sparsity >= 0.50 so sparse128 activates.
    max_active_ratio = max(0.05, min(0.95, 1.0 - target_sparsity))
    active_target = max(1, min(total_blocks, int(round(total_blocks * max_active_ratio))))
    if target_sparsity >= 0.5 and K % 128 == 0:
        active_target = min(active_target, total_blocks // 2)
    block_indices = list(range(total_blocks))
    rng.shuffle(block_indices)
    chosen = set(block_indices[:active_target])
    for blk in chosen:
        col = blk // blocks_per_col
        b_idx = blk % blocks_per_col
        k_start = b_idx * block_sz
        for k in range(k_start, k_start + block_sz):
            if rng.random() < fill_density:
                vals[k * N + col] = 1 if rng.random() < 0.5 else -1
    return vals


def generate_synthetic_bitnet_weights(
    d_model: int = 128,
    d_ff: int = 256,
    vocab_size: int = 64,
    seq_len: int = 4,
    num_layers: int = 2,
    sparsity: float = 0.75,
    seed: int = 81,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    if d_model % 128 != 0:
        raise ValueError("d_model must be a multiple of 128 for sparse128 fastpath")
    if d_ff % 128 != 0:
        raise ValueError("d_ff must be a multiple of 128 for sparse128 fastpath")
    rng = random.Random(seed)
    tensors: dict[str, dict[str, Any]] = {}

    # Token embedding table [vocab_size, d_model]
    emb_vals = []
    for tok in range(vocab_size):
        for col in range(d_model):
            # Deterministic sparse balanced ternary patterns so each token is distinct
            if ((tok * 17 + col * 13) % 5) == 0:
                emb_vals.append(1 if ((tok + col) % 2 == 0) else -1)
            else:
                emb_vals.append(0)
    tensors["model.embed_tokens.weight"] = {
        "shape": [vocab_size, d_model],
        "dtype": "I8",
        "values": emb_vals,
    }

    # Unit RMSNorm scale [1, d_model] (row 0 gathered for TRMSNorm)
    tensors["model.norm_unit.weight"] = {
        "shape": [1, d_model],
        "dtype": "I8",
        "values": [1] * d_model,
    }

    # All-zero activation canvas [seq_len, d_model] for sequence scatter construction
    tensors["model.zero_canvas"] = {
        "shape": [seq_len, d_model],
        "dtype": "I8",
        "values": [0] * (seq_len * d_model),
    }

    for layer_idx in range(num_layers):
        prefix = f"model.layers.{layer_idx}"
        for proj in ("self_attn.q_proj", "self_attn.k_proj", "self_attn.v_proj", "self_attn.o_proj"):
            tensors[f"{prefix}.{proj}.weight"] = {
                "shape": [d_model, d_model],
                "dtype": "I8",
                "values": _make_sparse128_ternary_matrix(d_model, d_model, sparsity, rng),
            }
        for mlp_proj in ("mlp.gate_proj", "mlp.up_proj"):
            tensors[f"{prefix}.{mlp_proj}.weight"] = {
                "shape": [d_model, d_ff],
                "dtype": "I8",
                "values": _make_sparse128_ternary_matrix(d_model, d_ff, sparsity, rng),
            }
        tensors[f"{prefix}.mlp.down_proj.weight"] = {
            "shape": [d_ff, d_model],
            "dtype": "I8",
            "values": _make_sparse128_ternary_matrix(d_ff, d_model, sparsity, rng),
        }

    tensors["lm_head.weight"] = {
        "shape": [d_model, vocab_size],
        "dtype": "I8",
        "values": _make_sparse128_ternary_matrix(d_model, vocab_size, sparsity, rng),
    }

    cfg = {
        "architecture": "bitnet-b1.58-ternary-transformer",
        "d_model": d_model,
        "d_ff": d_ff,
        "vocab_size": vocab_size,
        "seq_len": seq_len,
        "num_layers": num_layers,
        "target_sparsity": sparsity,
        "seed": seed,
    }
    return tensors, cfg


def _default_t81_bin() -> Path:
    repo_root = Path(__file__).resolve().parent.parent
    candidate = repo_root / "build" / "t81"
    if candidate.is_file():
        return candidate
    return Path("t81")


def import_shards_into_canonfs(
    shards_dir: Path,
    canonfs_root: Path,
    t81_bin: Path,
) -> dict[str, Any]:
    canonfs_root.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(t81_bin),
        "canonfs",
        "import",
        str(shards_dir),
        "--canonfs-root",
        str(canonfs_root),
        "--json",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(
            f"t81 canonfs import failed (exit {proc.returncode}): {proc.stderr.strip() or proc.stdout.strip()}"
        )
    data = json.loads(proc.stdout)
    manifest_ref = data.get("manifest_ref", "")
    path_to_hash: dict[str, str] = {}
    if manifest_ref:
        tmp_manifest = shards_dir.parent / ".canonfs_import_manifest.json"
        get_proc = subprocess.run(
            [
                str(t81_bin),
                "canonfs",
                "get",
                manifest_ref,
                "-o",
                str(tmp_manifest),
                "--canonfs-root",
                str(canonfs_root),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        _ = get_proc
        m_doc = json.loads(tmp_manifest.read_text(encoding="utf-8"))
        for entry in m_doc.get("entries", []):
            p = entry.get("path", "")
            ref = entry.get("object_ref", "")
            if p and ref:
                path_to_hash[p] = ref
        tmp_manifest.unlink(missing_ok=True)
    elif len(data.get("imported_paths", [])) == 1 and len(data.get("imported_objects", [])) == 1:
        path_to_hash[data["imported_paths"][0]] = data["imported_objects"][0]
    return {
        "path_to_canon_hash": path_to_hash,
        "manifest_ref": manifest_ref,
        "provenance_ref": data.get("provenance_ref", ""),
        "import_result": data,
    }


def pack_model_to_canonfs(
    tensors: dict[str, dict[str, Any]],
    out_dir: Path,
    canonfs_root: Path,
    t81_bin: Path | None = None,
    config: dict[str, Any] | None = None,
    zero_threshold: float | None = None,
) -> dict[str, Any]:
    t81_exe = t81_bin or _default_t81_bin()
    out_dir.mkdir(parents=True, exist_ok=True)
    shards_dir = out_dir / "shards"
    shards_dir.mkdir(parents=True, exist_ok=True)

    tensor_entries: dict[str, dict[str, Any]] = {}
    total_trits = 0
    total_zero_trits = 0
    total_s128_blocks = 0
    total_s128_skipped = 0

    for name in sorted(tensors.keys()):
        spec = tensors[name]
        shape = [int(d) for d in spec["shape"]]
        if len(shape) == 1:
            K, N = 1, shape[0]
        elif len(shape) == 2:
            K, N = shape[0], shape[1]
        else:
            # Flatten leading dims into K for SBDR1T2D rank-2 layout
            N = shape[-1]
            K = 1
            for d in shape[:-1]:
                K *= d
        trits, qinfo = ternarize_absmean(spec["values"], zero_threshold=zero_threshold)
        blob, stats = pack_sbdr1t2d(K, N, trits)
        rel_shard = f"{_safe_filename(name)}.sbdr1t2d"
        shard_path = shards_dir / rel_shard
        shard_path.write_bytes(blob)

        total_trits += stats["total_trits"]
        total_zero_trits += stats["zero_trits"]
        if stats["sparse128_eligible"]:
            total_s128_blocks += stats["sparse128_total_blocks"]
            total_s128_skipped += stats["sparse128_skipped_blocks"]

        tensor_entries[name] = {
            "name": name,
            "original_shape": shape,
            "packed_shape": [K, N],
            "shard_relpath": f"shards/{rel_shard}",
            "shard_file": rel_shard,
            "quantization": qinfo,
            **stats,
        }

    canon_import = import_shards_into_canonfs(shards_dir, canonfs_root, t81_exe)
    p2h = canon_import["path_to_canon_hash"]

    allowed_hashes: list[str] = []
    for name, entry in tensor_entries.items():
        chash = p2h.get(entry["shard_file"], "")
        if not chash:
            # Fallback to single-file put-file if recursive directory relative name differed
            pf = subprocess.run(
                [
                    str(t81_exe),
                    "canonfs",
                    "put-file",
                    str(shards_dir / entry["shard_file"]),
                    "--canonfs-root",
                    str(canonfs_root),
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            chash = pf.stdout.strip()
        entry["canon_hash"] = chash
        allowed_hashes.append(chash)

    manifest = {
        "schema": "t81.sbdr1t2d-model-manifest.v1",
        "config": config or {},
        "canonfs_root": str(canonfs_root.resolve()),
        "canonfs_import_manifest_ref": canon_import["manifest_ref"],
        "canonfs_import_provenance_ref": canon_import["provenance_ref"],
        "summary": {
            "tensor_count": len(tensor_entries),
            "total_trits": total_trits,
            "total_zero_trits": total_zero_trits,
            "overall_zero_trit_pct": round(
                (100.0 * total_zero_trits / total_trits) if total_trits else 0.0, 2
            ),
            "sparse128_total_blocks": total_s128_blocks,
            "sparse128_skipped_blocks": total_s128_skipped,
            "sparse128_block_skip_pct": round(
                (100.0 * total_s128_skipped / total_s128_blocks) if total_s128_blocks else 0.0, 2
            ),
        },
        "tensors": tensor_entries,
    }
    manifest_bytes = json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8")
    manifest["manifest_sha3_512"] = sha3_512_hex(manifest_bytes)
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    # Emit ready-to-use Axion policy allowing all packed tensor CanonHashes
    quoted_hashes = " ".join(f'"{h}"' for h in sorted(set(allowed_hashes)))
    policy_text = f"(policy\n  (tier 6)\n  (allowed-tensor-hashes [{quoted_hashes}]))\n"
    policy_path = out_dir / "axion_model.apl"
    policy_path.write_text(policy_text, encoding="utf-8")
    manifest["axion_policy_path"] = str(policy_path)
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def load_input_checkpoint(path: Path) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    if path.suffix == ".safetensors":
        tensors, meta = parse_safetensors(path)
        return tensors, {"source": str(path), "format": "safetensors", "metadata": meta}
    if path.suffix == ".json":
        obj = json.loads(path.read_text(encoding="utf-8"))
        tensors = obj.get("tensors", obj)
        cfg = obj.get("config", {})
        return tensors, cfg
    raise ValueError(f"unsupported checkpoint extension: {path.suffix} (expected .safetensors or .json)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pack ternary model into SBDR1T2D shards + CanonFS.")
    parser.add_argument("--input", type=Path, default=None, help="Input .safetensors or .json checkpoint")
    parser.add_argument("--write-synthetic-bitnet", action="store_true", help="Generate synthetic b1.58 transformer")
    parser.add_argument("--emit-safetensors", type=Path, default=None, help="Optionally save generated checkpoint as .safetensors")
    parser.add_argument("--out-dir", type=Path, required=True, help="Output directory for SBDR1T2D shards & manifest")
    parser.add_argument("--canonfs-root", type=Path, required=True, help="Target CanonFS root directory")
    parser.add_argument("--t81-bin", type=Path, default=_default_t81_bin(), help="Path to t81 binary")
    parser.add_argument("--d-model", type=int, default=128)
    parser.add_argument("--d-ff", type=int, default=256)
    parser.add_argument("--vocab-size", type=int, default=64)
    parser.add_argument("--seq-len", type=int, default=4)
    parser.add_argument("--num-layers", type=int, default=2)
    parser.add_argument("--sparsity", type=float, default=0.75)
    parser.add_argument("--seed", type=int, default=81)
    parser.add_argument("--zero-threshold", type=float, default=None)
    args = parser.parse_args(argv)

    if args.write_synthetic_bitnet:
        tensors, cfg = generate_synthetic_bitnet_weights(
            d_model=args.d_model,
            d_ff=args.d_ff,
            vocab_size=args.vocab_size,
            seq_len=args.seq_len,
            num_layers=args.num_layers,
            sparsity=args.sparsity,
            seed=args.seed,
        )
        if args.emit_safetensors is not None:
            write_safetensors(
                args.emit_safetensors,
                tensors,
                metadata={k: str(v) for k, v in cfg.items()},
            )
    elif args.input is not None:
        tensors, cfg = load_input_checkpoint(args.input)
    else:
        parser.error("either --input or --write-synthetic-bitnet is required")

    manifest = pack_model_to_canonfs(
        tensors=tensors,
        out_dir=args.out_dir,
        canonfs_root=args.canonfs_root,
        t81_bin=args.t81_bin,
        config=cfg,
        zero_threshold=args.zero_threshold,
    )
    print(json.dumps(manifest["summary"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
