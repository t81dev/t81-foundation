"""Counting, finite probability, recurrences, and polynomial generating functions."""

from __future__ import annotations

from fractions import Fraction as _Fraction
from itertools import combinations as _combinations
from itertools import permutations as _permutations
from math import comb as _comb
from typing import Callable, Hashable, Iterable, Mapping, Sequence, TypeVar

Element = TypeVar("Element", bound=Hashable)


def product_rule(counts: Iterable[int]) -> int:
    total = 1
    for count in counts:
        if count < 0:
            raise ValueError("counts must be >= 0")
        total *= count
    return total


def sum_rule(counts: Iterable[int]) -> int:
    total = 0
    for count in counts:
        if count < 0:
            raise ValueError("counts must be >= 0")
        total += count
    return total


def permutations_of(items: Iterable[Element], chosen: int | None = None) -> tuple[tuple[Element, ...], ...]:
    pool = tuple(items)
    width = len(pool) if chosen is None else chosen
    if width < 0:
        raise ValueError("chosen must be >= 0")
    return tuple(_permutations(pool, width))


def combinations_of(items: Iterable[Element], chosen: int) -> tuple[frozenset[Element], ...]:
    if chosen < 0:
        raise ValueError("chosen must be >= 0")
    pool = tuple(dict.fromkeys(items))
    return tuple(frozenset(combo) for combo in _combinations(pool, chosen))


def multiset_permutations(group_sizes: Sequence[int]) -> int:
    """n! / (n1! n2! ...) for a word whose repeated letters have the given sizes."""
    total = 0
    divisor = 1
    for size in group_sizes:
        if size < 0:
            raise ValueError("group sizes must be >= 0")
        total += size
        divisor *= _factorial(size)
    return _factorial(total) // divisor


def combinations_with_repetition(population: int, chosen: int) -> int:
    if population < 0 or chosen < 0:
        raise ValueError("population and chosen must be >= 0")
    if chosen == 0:
        return 1
    if population == 0:
        return 0
    return _comb(population + chosen - 1, chosen)


def pascal_row(exponent: int) -> tuple[int, ...]:
    if exponent < 0:
        raise ValueError("exponent must be >= 0")
    return tuple(_comb(exponent, index) for index in range(exponent + 1))


def pascal_identity_holds(total: int, chosen: int) -> bool:
    """C(n, k) = C(n-1, k-1) + C(n-1, k) for 0 < k <= n."""
    if total <= 0 or chosen <= 0 or chosen > total:
        raise ValueError("identity check requires 0 < chosen <= total")
    return _comb(total, chosen) == _comb(total - 1, chosen - 1) + _comb(total - 1, chosen)


def binomial_symmetry_holds(total: int, chosen: int) -> bool:
    if total < 0 or chosen < 0 or chosen > total:
        raise ValueError("symmetry check requires 0 <= chosen <= total")
    return _comb(total, chosen) == _comb(total, total - chosen)


def _factorial(count: int) -> int:
    result = 1
    for value in range(2, count + 1):
        result *= value
    return result


def inclusion_exclusion(intersections: Mapping[frozenset[Hashable], int], labels: Sequence[Hashable]) -> int:
    """Size of the union. `intersections` maps each non-empty label set to its intersection size."""
    names = tuple(dict.fromkeys(labels))
    if len(names) > 20:
        raise ValueError("inclusion-exclusion is limited to 20 sets")
    total = 0
    for mask in range(1, 1 << len(names)):
        chosen = frozenset(names[index] for index in range(len(names)) if (mask >> index) & 1)
        if chosen not in intersections:
            raise ValueError(f"missing intersection size for {sorted(chosen, key=repr)}")
        sign = 1 if bin(mask).count("1") % 2 else -1
        total += sign * intersections[chosen]
    return total


def surjection_count(items: int, boxes: int) -> int:
    """Number of surjective functions from a set of `items` onto a set of `boxes`."""
    if items < 0 or boxes < 0:
        raise ValueError("items and boxes must be >= 0")
    if boxes == 0:
        return 1 if items == 0 else 0
    total = 0
    for omitted in range(boxes + 1):
        sign = 1 if omitted % 2 == 0 else -1
        total += sign * _comb(boxes, omitted) * (boxes - omitted) ** items
    return total


def _fraction(numerator: int, denominator: int = 1) -> Fraction:
    if denominator == 0:
        raise ValueError("denominator must be non-zero")
    return _Fraction(numerator, denominator)


def uniform_probability(favorable: int, total: int) -> tuple[int, int]:
    """Reduced fraction favorable/total."""
    if total <= 0 or favorable < 0 or favorable > total:
        raise ValueError("favorable must lie in 0..total and total must be positive")
    value = _Fraction(favorable, total)
    return value.numerator, value.denominator


def conditional_probability(intersection: int, condition: int) -> tuple[int, int]:
    """Reduced fraction |A∩B| / |B| from integer counts."""
    if condition <= 0 or intersection < 0 or intersection > condition:
        raise ValueError("intersection must lie in 0..condition and condition must be positive")
    value = _Fraction(intersection, condition)
    return value.numerator, value.denominator


def bayes(
    prior: tuple[int, int], likelihood: tuple[int, int], marginal: tuple[int, int]
) -> tuple[int, int]:
    """Posterior = prior * likelihood / marginal, as a reduced fraction."""
    posterior = _fraction(*prior) * _fraction(*likelihood) / _fraction(*marginal)
    return posterior.numerator, posterior.denominator


def expected_value(pairs: Sequence[tuple[int, int]]) -> tuple[int, int]:
    """Expected value of (outcome, positive weight) pairs, as a reduced fraction."""
    if not pairs:
        raise ValueError("expected value requires at least one outcome")
    total_weight = 0
    weighted = _Fraction(0)
    for outcome, weight in pairs:
        if weight <= 0:
            raise ValueError("weights must be positive")
        total_weight += weight
        weighted += _Fraction(outcome) * weight
    value = weighted / total_weight
    return value.numerator, value.denominator


def variance(pairs: Sequence[tuple[int, int]]) -> tuple[int, int]:
    """Population variance of (outcome, positive weight) pairs, as a reduced fraction."""
    mean = _fraction(*expected_value(pairs))
    total_weight = sum(weight for _outcome, weight in pairs)
    second = sum(_Fraction(outcome) * outcome * weight for outcome, weight in pairs) / total_weight
    value = second - mean * mean
    return value.numerator, value.denominator


def events_independent(both: int, left: int, right: int, total: int) -> bool:
    """True when |A∩B| * |S| = |A| * |B| for finite counts."""
    if min(both, left, right, total) < 0 or both > left or both > right or left > total or right > total:
        raise ValueError("counts are inconsistent")
    return both * total == left * right


def recurrence_sequence(
    initial: Sequence[int], step: Callable[[tuple[int, ...]], int], count: int
) -> tuple[int, ...]:
    """Extend `initial` with step(history) until `count` terms exist."""
    if count < 0:
        raise ValueError("count must be >= 0")
    values = list(initial)
    if count <= len(values):
        return tuple(values[:count])
    while len(values) < count:
        values.append(step(tuple(values)))
    return tuple(values)


def linear_recurrence(coefficients: Sequence[int], initial: Sequence[int], count: int) -> tuple[int, ...]:
    """a(n) = c1*a(n-1) + c2*a(n-2) + ... with `initial` supplying the first order terms."""
    if count < 0:
        raise ValueError("count must be >= 0")
    if len(coefficients) != len(initial):
        raise ValueError("coefficients and initial terms must have the same length")
    if not coefficients:
        return ()
    values = list(initial)
    if count <= len(values):
        return tuple(values[:count])
    while len(values) < count:
        nxt = 0
        for index, coefficient in enumerate(coefficients):
            nxt += coefficient * values[-1 - index]
        values.append(nxt)
    return tuple(values)


def polynomial_multiply(left: Sequence[int], right: Sequence[int]) -> tuple[int, ...]:
    """Product of generating functions. Coefficients are lowest degree first."""
    if not left or not right:
        return ()
    out = [0] * (len(left) + len(right) - 1)
    for i, coef_a in enumerate(left):
        for j, coef_b in enumerate(right):
            out[i + j] += coef_a * coef_b
    return tuple(out)
