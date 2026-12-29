"""Trit-level reference machine: the kit's first non-VM candidate target.

Every value is a list of trits in {-1, 0, +1}, least significant first. All
arithmetic goes through two tables taken from spec/tisc-spec.md 5.2.1: the
full-adder table (sum and carry of three trits) and the trit product table.
Python integers appear only as trit symbols, list indices and widths, never
as numeric values of operands, so the model does not share the oracle's
integer arithmetic.

This is a software model on binary hardware. It demonstrates that the
conformance corpus can be consumed by an implementation built independently
of T81's C++ code; it is not evidence about ternary hardware.
"""

from __future__ import annotations

Trits = list[int]

_SYMBOL = {"-": -1, "0": 0, "+": 1}
_CHAR = {-1: "-", 0: "0", 1: "+"}


def _full_adder_table() -> dict[tuple[int, int, int], tuple[int, int]]:
    # tisc-spec 5.2.1: sum in {-3,-2} -> trit = sum + 3, carry = -1;
    # sum in {2,3} -> trit = sum - 3, carry = +1; otherwise carry = 0.
    table = {}
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                s = a + b + c
                if s <= -2:
                    table[(a, b, c)] = (s + 3, -1)
                elif s >= 2:
                    table[(a, b, c)] = (s - 3, 1)
                else:
                    table[(a, b, c)] = (s, 0)
    return table


class TritMachine:
    name = "trit-machine-model"

    FULL_ADDER = _full_adder_table()
    PRODUCT = {(a, b): (a * b) for a in (-1, 0, 1) for b in (-1, 0, 1)}
    NEGATE = {-1: 1, 0: 0, 1: -1}
    # A canonical remainder below div * 3^(shift+1) needs at most 8 subtractions of
    # div * 3^shift; more means the add/compare tables are not a valid arithmetic.
    MAX_SUBTRACTIONS_PER_DIGIT = 8
    PACK = {0: 0b00, 1: 0b01, -1: 0b11}
    UNPACK = {0b00: 0, 0b01: 1, 0b11: -1}

    # Representation boundary.

    @staticmethod
    def parse(s: str) -> Trits:
        return [_SYMBOL[ch] for ch in reversed(s)] or [0]

    @staticmethod
    def render(t: Trits) -> str:
        return "".join(_CHAR[x] for x in reversed(t))

    @staticmethod
    def normalize(t: Trits) -> Trits:
        t = list(t)
        while len(t) > 1 and t[-1] == 0:
            t.pop()
        return t or [0]

    # Primitive operations (RFC-0049).

    def neg(self, a: Trits) -> Trits:
        return self.normalize([self.NEGATE[x] for x in a])

    def add(self, a: Trits, b: Trits) -> Trits:
        out: Trits = []
        carry = 0
        for i in range(max(len(a), len(b))):
            x = a[i] if i < len(a) else 0
            y = b[i] if i < len(b) else 0
            s, carry = self.FULL_ADDER[(x, y, carry)]
            out.append(s)
        if carry:
            out.append(carry)
        return self.normalize(out)

    def sub(self, a: Trits, b: Trits) -> Trits:
        return self.add(a, self.neg(b))

    def mul(self, a: Trits, b: Trits) -> Trits:
        acc: Trits = [0]
        for shift, d in enumerate(b):
            if d == 0:
                continue
            partial = [0] * shift + [self.PRODUCT[(d, x)] for x in a]
            acc = self.add(acc, partial)
        return acc

    def sign(self, a: Trits) -> int:
        return self.normalize(a)[-1]

    def cmp(self, a: Trits, b: Trits) -> int:
        return self.sign(self.sub(a, b))

    def abs(self, a: Trits) -> Trits:
        return self.neg(a) if self.sign(a) < 0 else self.normalize(a)

    def div_trunc(self, a: Trits, b: Trits) -> tuple[Trits, Trits]:
        """Truncating division; raises ZeroDivisionError for DIVISION_FAULT."""
        if self.sign(b) == 0:
            raise ZeroDivisionError
        rem, div = self.abs(a), self.abs(b)
        quot: Trits = [0]
        for shift in range(len(rem) - len(div) + 1, -1, -1):
            scaled = [0] * shift + div
            unit = [0] * shift + [1]
            steps = 0
            while self.cmp(rem, scaled) >= 0:
                rem = self.sub(rem, scaled)
                quot = self.add(quot, unit)
                steps += 1
                if steps > self.MAX_SUBTRACTIONS_PER_DIGIT:
                    raise RuntimeError("long division did not converge")
        if self.sign(a) * self.sign(b) < 0:
            quot = self.neg(quot)
        if self.sign(a) < 0:
            rem = self.neg(rem)
        return quot, rem

    def fits(self, t: Trits, width: int) -> bool:
        return len(self.normalize(t)) <= width

    # RFC-0044 packed encoding.

    def pack(self, trits: Trits) -> bytes:
        out = bytearray((len(trits) + 3) // 4)
        for i, t in enumerate(trits):
            out[i // 4] |= self.PACK[t] << (2 * (i % 4))
        return bytes(out)

    def unpack(self, data: bytes, count: int) -> Trits:
        """Raises ValueError carrying the corpus fault class."""
        if len(data) != (count + 3) // 4:
            raise ValueError("PACKED_LENGTH")
        out: Trits = []
        for i in range(count):
            code = (data[i // 4] >> (2 * (i % 4))) & 0b11
            if code not in self.UNPACK:
                raise ValueError("FORBIDDEN_PATTERN")
            out.append(self.UNPACK[code])
        if count % 4 and data[-1] >> (2 * (count % 4)):
            raise ValueError("NONZERO_TAIL")
        return out


def execute(machine: TritMachine, vector: dict) -> dict:
    """Run one corpus vector; return {'value': ...} or {'fault': ...}."""
    op, args = vector["op"], vector["args"]
    m = machine
    if op == "pack":
        return {"value": m.pack([_SYMBOL[c] for c in args["trits"]]).hex()}
    if op == "unpack":
        try:
            trits = m.unpack(bytes.fromhex(args["bytes"]), args["count"])
        except ValueError as exc:
            return {"fault": str(exc)}
        return {"value": "".join(_CHAR[t] for t in trits)}

    a = m.parse(args["a"])
    b = m.parse(args["b"]) if "b" in args else None
    if op == "neg":
        return {"value": m.render(m.neg(a))}
    if op == "abs":
        return {"value": m.render(m.abs(a))}
    if op == "sign":
        return {"value": _CHAR[m.sign(a)]}
    if op == "normalize":
        return {"value": m.render(m.normalize(a))}
    if op == "add":
        return {"value": m.render(m.add(a, b))}
    if op == "sub":
        return {"value": m.render(m.sub(a, b))}
    if op == "mul":
        return {"value": m.render(m.mul(a, b))}
    if op == "cmp":
        return {"value": _CHAR[m.cmp(a, b)]}
    if op in ("div_trunc", "mod_trunc"):
        try:
            q, r = m.div_trunc(a, b)
        except ZeroDivisionError:
            return {"fault": "DIVISION_FAULT"}
        return {"value": m.render(q if op == "div_trunc" else r)}
    if op in ("add_fixed", "mul_fixed"):
        res = m.add(a, b) if op == "add_fixed" else m.mul(a, b)
        return {"value": m.render(res)} if m.fits(res, args["width"]) else {"fault": "OVERFLOW"}
    raise KeyError(f"unsupported op {op}")
