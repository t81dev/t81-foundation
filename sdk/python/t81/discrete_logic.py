"""Finite propositional checks, inference steps, and binary Boolean minimization.

Original algorithms on {-1, 0, +1} and on {0, 1}. No textbook exercises or wording.
"""

from __future__ import annotations

from typing import Callable, Iterable, Mapping, Sequence

Trit = int
TRITS: tuple[Trit, ...] = (-1, 0, 1)


def _trit(value: int) -> Trit:
    if value not in TRITS:
        raise ValueError(f"trit must be -1, 0, or +1, got {value}")
    return value


def _bit(value: int) -> int:
    if value not in (0, 1):
        raise ValueError(f"bit must be 0 or 1, got {value}")
    return value


def _rows(arity: int, values: Sequence[int]) -> tuple[tuple[int, ...], ...]:
    if arity < 0:
        raise ValueError("arity must be >= 0")
    rows: list[tuple[int, ...]] = [()]
    for _ in range(arity):
        rows = [row + (item,) for row in rows for item in values]
    return tuple(rows)


def _fold_forall(values: Sequence[Trit]) -> Trit:
    saw_zero = False
    for value in values:
        if value == -1:
            return -1
        if value == 0:
            saw_zero = True
    return 0 if saw_zero else 1


def _fold_exists(values: Sequence[Trit]) -> Trit:
    saw_zero = False
    for value in values:
        if value == 1:
            return 1
        if value == 0:
            saw_zero = True
    return 0 if saw_zero else -1


def satisfiable(formula: Callable[..., Trit], arity: int, *, limit: int = 8) -> bool:
    """True when some trit assignment makes `formula` return +1."""
    if arity > limit:
        raise ValueError(f"satisfiability check is limited to {limit} variables")
    return any(_trit(formula(*row)) == 1 for row in _rows(arity, TRITS))


def satisfying_assignment(
    formula: Callable[..., Trit], arity: int, *, limit: int = 8
) -> tuple[Trit, ...] | None:
    """One trit assignment that makes `formula` return +1, or None."""
    if arity > limit:
        raise ValueError(f"satisfiability check is limited to {limit} variables")
    for row in _rows(arity, TRITS):
        if _trit(formula(*row)) == 1:
            return row
    return None


def argument_valid(
    premises: Sequence[Callable[..., Trit]],
    conclusion: Callable[..., Trit],
    arity: int,
    *,
    limit: int = 8,
) -> bool:
    """True when every assignment that makes every premise +1 also makes the conclusion +1."""
    if arity > limit:
        raise ValueError(f"argument check is limited to {limit} variables")
    for row in _rows(arity, TRITS):
        if all(_trit(premise(*row)) == 1 for premise in premises):
            if _trit(conclusion(*row)) != 1:
                return False
    return True


def contradictory(
    formulas: Sequence[Callable[..., Trit]], arity: int, *, limit: int = 8
) -> bool:
    """True when no trit assignment makes every formula +1."""
    if arity > limit:
        raise ValueError(f"contradiction check is limited to {limit} variables")
    for row in _rows(arity, TRITS):
        if all(_trit(formula(*row)) == 1 for formula in formulas):
            return False
    return True


def quantify(
    domain: Iterable[object],
    quantifiers: Sequence[tuple[str, str]],
    body: Callable[[Mapping[str, object]], Trit],
    *,
    limit: int = 4096,
) -> Trit:
    """Evaluate nested finite quantifiers. `quantifiers` is outer-first (kind, name)."""
    carrier = tuple(domain)
    span = 1
    for kind, name in quantifiers:
        if kind not in ("forall", "exists"):
            raise ValueError(f"unknown quantifier {kind}")
        if not isinstance(name, str) or not name:
            raise ValueError("quantifier name must be a non-empty string")
        span *= max(len(carrier), 1)
        if span > limit:
            raise ValueError(f"quantifier expansion exceeds {limit} assignments")
    names = [name for _, name in quantifiers]
    if len(names) != len(set(names)):
        raise ValueError("quantifier names must be unique")

    def walk(index: int, env: dict[str, object]) -> Trit:
        if index == len(quantifiers):
            return _trit(body(dict(env)))
        kind, name = quantifiers[index]
        if not carrier:
            return 1 if kind == "forall" else -1
        results = []
        for item in carrier:
            env[name] = item
            results.append(walk(index + 1, env))
            del env[name]
        if kind == "forall":
            return _fold_forall(results)
        return _fold_exists(results)

    return walk(0, {})


def modus_ponens(antecedent: Trit, implication: Trit, consequent: Trit) -> bool:
    """The step fires only when both premises are +1, and then the consequent is +1."""
    if _trit(antecedent) == 1 and _trit(implication) == 1:
        return _trit(consequent) == 1
    return False


def modus_tollens(antecedent: Trit, implication: Trit, consequent: Trit) -> bool:
    """From implication +1 and consequent -1, the antecedent must be -1."""
    if _trit(implication) == 1 and _trit(consequent) == -1:
        return _trit(antecedent) == -1
    return False


def hypothetical_syllogism(ab: Trit, bc: Trit, ac: Trit) -> bool:
    """From A→B and B→C both +1, A→C must be +1."""
    if _trit(ab) == 1 and _trit(bc) == 1:
        return _trit(ac) == 1
    return False


def disjunctive_syllogism(disjunction: Trit, denied: Trit, other: Trit) -> bool:
    """From A∨B = +1 and A = -1, B must be +1."""
    if _trit(disjunction) == 1 and _trit(denied) == -1:
        return _trit(other) == 1
    return False


def addition(premise: Trit, disjunction: Trit) -> bool:
    """From a +1 premise, a disjunction that includes it is +1."""
    if _trit(premise) == 1:
        return _trit(disjunction) == 1
    return False


def simplification(conjunction: Trit, conjunct: Trit) -> bool:
    """From a +1 conjunction, each conjunct is +1."""
    if _trit(conjunction) == 1:
        return _trit(conjunct) == 1
    return False


def conjunction_introduction(left: Trit, right: Trit, conjunction: Trit) -> bool:
    """From two +1 premises, their conjunction is +1."""
    if _trit(left) == 1 and _trit(right) == 1:
        return _trit(conjunction) == 1
    return False


def _literal_negation(literal: str) -> str:
    if not literal or literal == "~" or literal.startswith("~~"):
        raise ValueError(f"bad literal {literal!r}")
    if literal.startswith("~"):
        return literal[1:]
    return "~" + literal


def resolve(left: Iterable[str], right: Iterable[str]) -> frozenset[str] | None:
    """Resolvent of two clauses on exactly one complementary literal, or None."""
    left_set = frozenset(left)
    right_set = frozenset(right)
    for clause in (left_set, right_set):
        for literal in clause:
            if _literal_negation(literal) in clause:
                raise ValueError("clause contains a literal and its negation")
    pivots = [literal for literal in left_set if _literal_negation(literal) in right_set]
    if len(pivots) != 1:
        return None
    pivot = pivots[0]
    return frozenset(
        literal
        for literal in left_set | right_set
        if literal != pivot and literal != _literal_negation(pivot)
    )


def bool_not(value: int) -> int:
    return 1 - _bit(value)


def bool_and(left: int, right: int) -> int:
    return _bit(left) & _bit(right)


def bool_or(left: int, right: int) -> int:
    return _bit(left) | _bit(right)


def bool_xor(left: int, right: int) -> int:
    return _bit(left) ^ _bit(right)


def bool_implies(antecedent: int, consequent: int) -> int:
    return bool_or(bool_not(antecedent), consequent)


def bool_iff(left: int, right: int) -> int:
    return 1 if _bit(left) == _bit(right) else 0


def minterms(formula: Callable[..., int], arity: int, *, limit: int = 12) -> tuple[int, ...]:
    """Integer indexes of the rows where `formula` is 1. Bit 0 of the index is the last argument."""
    if arity < 0 or arity > limit:
        raise ValueError(f"minterm enumeration is limited to {limit} variables")
    found: list[int] = []
    for row in _rows(arity, (0, 1)):
        value = formula(*row)
        if value not in (0, 1):
            raise ValueError("Boolean formula must return 0 or 1")
        if value == 1:
            index = 0
            for bit in row:
                index = (index << 1) | bit
            found.append(index)
    return tuple(found)


def _bits(value: int, width: int) -> tuple[int, ...]:
    return tuple((value >> shift) & 1 for shift in range(width - 1, -1, -1))


def _combine(left: tuple[int | None, ...], right: tuple[int | None, ...]) -> tuple[int | None, ...] | None:
    merged: list[int | None] = []
    differences = 0
    for a, b in zip(left, right):
        if a == b:
            merged.append(a)
        elif a is None or b is None:
            return None
        else:
            differences += 1
            if differences > 1:
                return None
            merged.append(None)
    if differences != 1:
        return None
    return tuple(merged)


def minimize_dnf(
    onset: Iterable[int],
    arity: int,
    dont_cares: Iterable[int] = (),
    *,
    exact_limit: int = 20,
) -> tuple[tuple[int | None, ...], ...]:
    """A DNF cover of `onset`. The cover is minimum when at most `exact_limit` primes remain.

    Bits are most-significant first. None is a removed variable. Don't-care indexes may be
    used to build larger implicants and need not be covered.
    """
    if arity < 0 or arity > 16:
        raise ValueError("arity must be between 0 and 16")
    required = set(onset)
    optional = set(dont_cares) - required
    span = 1 << arity
    for index in required | optional:
        if index < 0 or index >= span:
            raise ValueError(f"minterm {index} is outside 0..{span - 1}")
    current: dict[tuple[int | None, ...], frozenset[int]] = {
        _bits(index, arity): (frozenset([index]) if index in required else frozenset())
        for index in required | optional
    }
    primes: dict[tuple[int | None, ...], frozenset[int]] = {}
    while current:
        used: set[tuple[int | None, ...]] = set()
        nxt: dict[tuple[int | None, ...], frozenset[int]] = {}
        items = list(current.items())
        for i, (mask_a, cover_a) in enumerate(items):
            for mask_b, cover_b in items[i + 1 :]:
                combined = _combine(mask_a, mask_b)
                if combined is None:
                    continue
                used.add(mask_a)
                used.add(mask_b)
                nxt[combined] = nxt.get(combined, frozenset()) | cover_a | cover_b
        for mask, cover in current.items():
            if mask not in used and cover:
                primes[mask] = primes.get(mask, frozenset()) | cover
        current = nxt
    if not required:
        return ()
    items = list(primes.items())
    chosen: list[tuple[int | None, ...]] = []
    covered: set[int] = set()
    while True:
        pending = required - covered
        if not pending:
            break
        buckets: dict[int, list[int]] = {minterm: [] for minterm in pending}
        for index, (_mask, cover) in enumerate(items):
            for minterm in cover & pending:
                buckets[minterm].append(index)
        essentials = {idxs[0] for idxs in buckets.values() if len(idxs) == 1}
        if not essentials:
            break
        for index in sorted(essentials):
            chosen.append(items[index][0])
            covered |= set(items[index][1])
    pending = required - covered
    if pending:
        rest = [(mask, cover) for mask, cover in items if cover & pending]
        best: list[tuple[int | None, ...]] | None = None
        if len(rest) <= exact_limit:
            for selector in range(1 << len(rest)):
                got: set[int] = set()
                picks: list[tuple[int | None, ...]] = []
                for index in range(len(rest)):
                    if (selector >> index) & 1:
                        got |= set(rest[index][1])
                        picks.append(rest[index][0])
                if pending <= got and (best is None or len(picks) < len(best)):
                    best = picks
            if best is None:
                raise ValueError("onset has no DNF cover")
            chosen.extend(best)
        else:
            remaining = set(pending)
            pool = list(rest)
            while remaining:
                pool.sort(key=lambda item: -len(set(item[1]) & remaining))
                mask, cover = pool.pop(0)
                if not (set(cover) & remaining):
                    raise ValueError("onset has no DNF cover")
                chosen.append(mask)
                remaining -= set(cover)

    def sort_key(mask: tuple[int | None, ...]) -> tuple[int, ...]:
        return tuple(-1 if bit is None else bit for bit in mask)

    return tuple(sorted(set(chosen), key=sort_key))


def dnf_covers(implicants: Sequence[Sequence[int | None]], bits: Sequence[int]) -> bool:
    """True when a minimized DNF accepts this bit row."""
    for implicant in implicants:
        if len(implicant) != len(bits):
            raise ValueError("implicant width differs from the assignment")
        if all(bit is None or bit == bits[index] for index, bit in enumerate(implicant)):
            return True
    return False


def proof_by_cases(
    cases: Sequence[Callable[..., Trit]],
    conclusion: Callable[..., Trit],
    arity: int,
    *,
    limit: int = 8,
) -> bool:
    """True when the cases cover every assignment and each case forces the conclusion."""
    if arity > limit:
        raise ValueError(f"case check is limited to {limit} variables")
    for row in _rows(arity, TRITS):
        if not any(_trit(case(*row)) == 1 for case in cases):
            return False
        if _trit(conclusion(*row)) != 1:
            return False
    return True


def resolution_refutation(clauses: Iterable[Iterable[str]], *, limit: int = 128) -> bool:
    """True when resolution derives the empty clause from the given clauses."""
    known: list[frozenset[str]] = []
    seen: set[frozenset[str]] = set()
    for clause in clauses:
        parsed = frozenset(clause)
        if not parsed:
            return True
        if parsed not in seen:
            seen.add(parsed)
            known.append(parsed)
    index = 0
    while index < len(known):
        for earlier in range(index):
            resolvent = resolve(known[index], known[earlier])
            if resolvent is None:
                continue
            if not resolvent:
                return True
            if resolvent not in seen:
                if len(seen) >= limit:
                    raise ValueError(f"resolution search exceeds {limit} clauses")
                seen.add(resolvent)
                known.append(resolvent)
        index += 1
    return False


def maxterms(formula: Callable[..., int], arity: int, *, limit: int = 12) -> tuple[int, ...]:
    """Integer indexes of the rows where a Boolean formula is 0."""
    if arity < 0 or arity > limit:
        raise ValueError(f"maxterm enumeration is limited to {limit} variables")
    found = []
    for row in _rows(arity, (0, 1)):
        value = formula(*row)
        if value not in (0, 1):
            raise ValueError("Boolean formula must return 0 or 1")
        if value == 0:
            index = 0
            for bit in row:
                index = (index << 1) | bit
            found.append(index)
    return tuple(found)


def eval_gates(
    inputs: Mapping[str, int],
    gates: Sequence[tuple[str, str, tuple[str, ...]]],
) -> dict[str, int]:
    """Evaluate a combinational circuit. Each gate is (output name, op, input names)."""
    wires = {name: _bit(value) for name, value in inputs.items()}
    outputs: dict[str, int] = {}
    for name, op, args in gates:
        if name in wires:
            raise ValueError(f"wire {name} is assigned twice")
        values = [_bit(wires[arg]) for arg in args]
        if op == "not":
            if len(values) != 1:
                raise ValueError("not takes one input")
            result = 1 - values[0]
        elif op == "and":
            result = 1 if values and all(value == 1 for value in values) else 0
        elif op == "or":
            result = 1 if any(value == 1 for value in values) else 0
        elif op == "xor":
            result = 0
            for value in values:
                result ^= value
        elif op == "nand":
            result = 0 if values and all(value == 1 for value in values) else 1
        elif op == "nor":
            result = 0 if any(value == 1 for value in values) else 1
        else:
            raise ValueError(f"unknown gate {op}")
        wires[name] = result
        outputs[name] = result
    return outputs
