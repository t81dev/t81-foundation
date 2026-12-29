#!/usr/bin/env python3
"""Corpus generator for the ternary substrate conformance kit.

The oracle computes every expected result with Python's arbitrary-precision
integers and converts to balanced ternary only at the boundary. It never
executes trit-level arithmetic, so it stays independent of `trit_machine.py`
and of the C++ surfaces checked by `cpp/substrate_kit_runner.cpp`.

Usage:
    python3 oracle.py --write           # regenerate corpus.v1.json
    python3 oracle.py --check           # exit 1 if the committed corpus drifts
    python3 oracle.py --tsv-out F.tsv   # flat view of corpus.v1.json for the C++ runner
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORPUS_JSON = HERE / "corpus.v1.json"

SCHEMA = "t81.substrate-conformance-corpus.v1"
CORPUS_VERSION = "0.1.0"
SEED = 0x7E81_5B57_0000_0001
FIXED_WIDTHS = (3, 9, 27)

FAULT_CLASSES = {
    "OVERFLOW": "Fixed-width result does not fit in N trits (tisc-spec 5.2.1, T81Int<N> exception trap).",
    "DIVISION_FAULT": "Divisor is zero (tisc-spec 5.2.1, DIV/MOD explicit fault).",
    "PACKED_LENGTH": "Packed byte count is not ceil(trit_count / 4) (RFC-0044).",
    "FORBIDDEN_PATTERN": "A used 2-bit slot holds the forbidden pattern 0b10 (RFC-0044).",
    "NONZERO_TAIL": "Unused bits in the final byte are not zero (RFC-0044).",
}

SOURCES = {
    "neg": "spec/tisc-spec.md 5.2.1 (RFC-0049 3, negation)",
    "add": "spec/tisc-spec.md 5.2.1 (RFC-0049 4, addition and carry law)",
    "sub": "spec/tisc-spec.md 5.2.1 (RFC-0049 5, a - b = a + (-b))",
    "mul": "spec/tisc-spec.md 5.2.1 (RFC-0049 6, multiplication)",
    "cmp": "spec/tisc-spec.md 5.2.1 (RFC-0049 7, value-based comparison)",
    "sign": "RFC-0049 3 (sign extraction)",
    "abs": "RFC-0049 3 (absolute value)",
    "normalize": "RFC-0049 2 (canonical representation rule)",
    "div_trunc": "spec/tisc-spec.md 5.2.1 (DIV: truncation toward zero, DivisionFault)",
    "mod_trunc": "spec/tisc-spec.md 5.2.1 (MOD: a = trunc(a/b)*b + r, DivisionFault)",
    "add_fixed": "spec/tisc-spec.md 5.2.1 (T81Int<N> exception trap)",
    "mul_fixed": "spec/tisc-spec.md 5.2.1 (T81Int<N> exception trap)",
    "pack": "spec/tisc-spec.md 5.2.2 (RFC-0044 packed-trit encoding)",
    "unpack": "spec/tisc-spec.md 5.2.2 (RFC-0044 validation contract)",
}

_DIGIT = {-1: "-", 0: "0", 1: "+"}
_VALUE = {"-": -1, "0": 0, "+": 1}


def to_bt(n: int) -> str:
    """Canonical balanced ternary, most significant trit first."""
    if n == 0:
        return "0"
    out = []
    while n != 0:
        r = n % 3
        if r == 2:
            r = -1
        out.append(_DIGIT[r])
        n = (n - r) // 3
    return "".join(reversed(out))


def from_bt(s: str) -> int:
    v = 0
    for ch in s:
        v = v * 3 + _VALUE[ch]
    return v


def trit_seq(values: list[int]) -> str:
    """Index-ordered trit sequence (character k is trit k); used by pack/unpack."""
    return "".join(_DIGIT[t] for t in values)


class SplitMix64:
    """Version-stable PRNG so the corpus does not depend on CPython's `random`."""

    def __init__(self, seed: int) -> None:
        self.state = seed & 0xFFFF_FFFF_FFFF_FFFF

    def next(self) -> int:
        self.state = (self.state + 0x9E37_79B9_7F4A_7C15) & 0xFFFF_FFFF_FFFF_FFFF
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58_476D_1CE4_E5B9) & 0xFFFF_FFFF_FFFF_FFFF
        z = ((z ^ (z >> 27)) * 0x94D0_49BB_1331_11EB) & 0xFFFF_FFFF_FFFF_FFFF
        return z ^ (z >> 31)

    def below(self, n: int) -> int:
        return self.next() % n

    def signed_trits(self, max_trits: int) -> int:
        """Random integer whose canonical form has 1..max_trits trits."""
        width = 1 + self.below(max_trits)
        v = 0
        for _ in range(width):
            v = v * 3 + (self.below(3) - 1)
        return v


def edge_values() -> list[int]:
    vals = {0, 1, -1, 2, -2, 3, -3, 4, -4}
    for k in range(1, 46):
        half = (3**k - 1) // 2  # largest value representable in k trits
        vals.update({half, -half, half + 1, -(half + 1), 3**k, -(3**k)})
    for p in (63, 64, 127, 128):
        vals.update({2**p - 1, -(2**p), 2**p, -(2**p) - 1})
    return sorted(vals, key=lambda v: (abs(v), v))


def trunc_divmod(a: int, b: int) -> tuple[int, int]:
    q = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        q = -q
    return q, a - q * b


def fixed_max(n: int) -> int:
    return (3**n - 1) // 2


def value(v: int) -> dict:
    return {"value": to_bt(v)}


def build_vectors() -> list[dict]:
    rng = SplitMix64(SEED)
    edges = edge_values()
    singles = edges + [rng.signed_trits(100) for _ in range(80)]
    pairs: list[tuple[int, int]] = []
    small = [v for v in edges if abs(v) <= 3**6]
    for a in small[::3]:
        for b in small[::7]:
            pairs.append((a, b))
    pairs += [(rng.signed_trits(60), rng.signed_trits(60)) for _ in range(100)]
    pairs += [(rng.signed_trits(45), rng.signed_trits(8)) for _ in range(60)]

    vectors: list[dict] = []

    def emit(op: str, args: dict, expect: dict) -> None:
        vectors.append({
            "id": f"{op}-{sum(1 for v in vectors if v['op'] == op):04d}",
            "op": op,
            "args": args,
            "expect": expect,
        })

    for a in singles:
        emit("neg", {"a": to_bt(a)}, value(-a))
        emit("abs", {"a": to_bt(a)}, value(abs(a)))
        emit("sign", {"a": to_bt(a)}, {"value": _DIGIT[(a > 0) - (a < 0)]})

    for a in singles[::4]:
        for pad in (1, 3):
            padded = "0" * pad + to_bt(a)
            emit("normalize", {"a": padded}, value(a))
            emit("sign", {"a": padded}, {"value": _DIGIT[(a > 0) - (a < 0)]})
            emit("neg", {"a": padded}, value(-a))
            emit("abs", {"a": padded}, value(abs(a)))

    for a, b in pairs:
        emit("add", {"a": to_bt(a), "b": to_bt(b)}, value(a + b))
        emit("sub", {"a": to_bt(a), "b": to_bt(b)}, value(a - b))
        emit("mul", {"a": to_bt(a), "b": to_bt(b)}, value(a * b))
        emit("cmp", {"a": to_bt(a), "b": to_bt(b)}, {"value": _DIGIT[(a > b) - (a < b)]})
        if b == 0:
            emit("div_trunc", {"a": to_bt(a), "b": "0"}, {"fault": "DIVISION_FAULT"})
            emit("mod_trunc", {"a": to_bt(a), "b": "0"}, {"fault": "DIVISION_FAULT"})
        else:
            q, r = trunc_divmod(a, b)
            emit("div_trunc", {"a": to_bt(a), "b": to_bt(b)}, value(q))
            emit("mod_trunc", {"a": to_bt(a), "b": to_bt(b)}, value(r))

    for a in singles[::9]:
        emit("cmp", {"a": "00" + to_bt(a), "b": to_bt(a)}, {"value": "0"})

    for n in FIXED_WIDTHS:
        m = fixed_max(n)
        operands = sorted({0, 1, -1, 2, -2, m, -m, m - 1, -(m - 1), m // 2, -(m // 2),
                           m // 3, -(m // 3), 3 ** (n // 2), -(3 ** (n // 2))})
        operands += [rng.below(2 * m + 1) - m for _ in range(5)]
        for a in operands:
            for b in operands[::3]:
                for op, res in (("add_fixed", a + b), ("mul_fixed", a * b)):
                    exp = value(res) if abs(res) <= m else {"fault": "OVERFLOW"}
                    emit(op, {"a": to_bt(a), "b": to_bt(b), "width": n}, exp)

    for count in list(range(0, 13)) + [31, 32, 33, 64, 81]:
        for _ in range(3 if count else 1):
            trits = [rng.below(3) - 1 for _ in range(count)]
            packed = bytearray((count + 3) // 4)
            for i, t in enumerate(trits):
                packed[i // 4] |= {0: 0b00, 1: 0b01, -1: 0b11}[t] << (2 * (i % 4))
            seq = trit_seq(trits)
            emit("pack", {"trits": seq}, {"value": packed.hex()})
            emit("unpack", {"bytes": packed.hex(), "count": count}, {"value": seq})
            if count:
                bad = bytearray(packed)
                slot = rng.below(count)
                bad[slot // 4] = (bad[slot // 4] & ~(0b11 << (2 * (slot % 4)))) | (0b10 << (2 * (slot % 4)))
                emit("unpack", {"bytes": bad.hex(), "count": count}, {"fault": "FORBIDDEN_PATTERN"})
                emit("unpack", {"bytes": packed.hex() + "00", "count": count}, {"fault": "PACKED_LENGTH"})
                if count % 4:
                    tail = bytearray(packed)
                    tail[-1] |= 0b01 << (2 * (count % 4))
                    emit("unpack", {"bytes": tail.hex(), "count": count}, {"fault": "NONZERO_TAIL"})
    return vectors


def vectors_digest(vectors: list[dict]) -> str:
    canon = json.dumps(vectors, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha3_512(canon).hexdigest()


def build_corpus() -> dict:
    vectors = build_vectors()
    return {
        "schema": SCHEMA,
        "corpus_version": CORPUS_VERSION,
        "status": "experimental; not normative. Expected values derive from accepted RFC-0049, RFC-0044 and spec/tisc-spec.md 5.2.1-5.2.2.",
        "claims": "Correctness only. Passing this corpus says nothing about speed, energy, area or any advantage of ternary representation.",
        "generator": {
            "path": "research/experiments/ternary_substrate_kit/oracle.py",
            "oracle": "python-arbitrary-precision-int",
            "prng": "splitmix64",
            "seed": hex(SEED),
        },
        "encoding": {
            "numbers": "Canonical balanced ternary, most significant trit first, digits '-','0','+'; zero is '0'. Inputs to 'normalize' and some 'cmp' vectors carry leading zeros on purpose.",
            "trit_sequences": "pack/unpack use index order: character k is trit k (k = 0 first).",
            "bytes": "Lowercase hex, byte 0 first.",
            "fault_precedence": "Every fault vector violates exactly one rule; precedence between simultaneous faults is unspecified upstream and is not tested.",
        },
        "op_sources": SOURCES,
        "fault_classes": FAULT_CLASSES,
        "vector_count": len(vectors),
        "vectors_sha3_512": vectors_digest(vectors),
        "vectors": vectors,
    }


TSV_COLUMNS = ("id", "op", "a", "b", "width", "a_dec", "b_dec", "kind", "expect", "expect_dec")


def tsv_rows(corpus: dict) -> list[str]:
    rows = ["\t".join(TSV_COLUMNS)]
    for v in corpus["vectors"]:
        args, exp = v["args"], v["expect"]
        if v["op"] == "pack":
            a, b, width = args["trits"] or ".", ".", "."
        elif v["op"] == "unpack":
            a, b, width = args["bytes"] or ".", ".", str(args["count"])
        else:
            a, b, width = args["a"], args.get("b", "."), str(args.get("width", "."))
        numeric = v["op"] not in ("pack", "unpack")
        a_dec = str(from_bt(a)) if numeric else "."
        b_dec = str(from_bt(b)) if numeric and b != "." else "."
        if "fault" in exp:
            kind, expect, expect_dec = "fault", exp["fault"], "."
        else:
            kind, expect = "value", exp["value"] or "."
            expect_dec = str(from_bt(expect)) if numeric else "."
        rows.append("\t".join((v["id"], v["op"], a, b, width, a_dec, b_dec, kind, expect, expect_dec)))
    return rows


def render(corpus: dict) -> str:
    """Header fields indented, one compact vector per line, for reviewable diffs."""
    head = {k: v for k, v in corpus.items() if k != "vectors"}
    body = json.dumps(head, indent=1)[:-2]
    lines = [json.dumps(v, sort_keys=True, separators=(",", ":")) for v in corpus["vectors"]]
    return body + ',\n "vectors": [\n' + ",\n".join(lines) + "\n ]\n}\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="regenerate corpus.v1.json")
    group.add_argument("--check", action="store_true", help="fail if corpus.v1.json drifts")
    group.add_argument("--tsv-out", type=Path, help="derive the flat TSV view from corpus.v1.json")
    args = parser.parse_args()
    if args.tsv_out:
        corpus = json.loads(CORPUS_JSON.read_text(encoding="utf-8"))
        if vectors_digest(corpus["vectors"]) != corpus["vectors_sha3_512"]:
            print(f"{CORPUS_JSON.name}: digest mismatch", file=sys.stderr)
            return 1
        args.tsv_out.write_bytes(("\n".join(tsv_rows(corpus)) + "\n").encode("utf-8"))
        print(f"wrote {args.tsv_out}")
        return 0
    js = render(build_corpus())
    if args.write:
        CORPUS_JSON.write_bytes(js.encode("utf-8"))
        print(f"wrote {CORPUS_JSON.name}")
        return 0
    if not CORPUS_JSON.exists() or CORPUS_JSON.read_text(encoding="utf-8") != js:
        print(f"corpus drift: {CORPUS_JSON.name}; rerun oracle.py --write", file=sys.stderr)
        return 1
    print("corpus matches generator")
    return 0


if __name__ == "__main__":
    sys.exit(main())
