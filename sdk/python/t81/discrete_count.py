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


def polynomial_add(left: Sequence[int], right: Sequence[int]) -> tuple[int, ...]:
    width = max(len(left), len(right), 0)
    return tuple(
        (left[index] if index < len(left) else 0) + (right[index] if index < len(right) else 0)
        for index in range(width)
    )


def _perfect_square(value: int) -> int | None:
    if value < 0:
        return None
    root = int(value**0.5)
    while (root + 1) ** 2 <= value:
        root += 1
    return root if root * root == value else None


def _rational_term(coefficients: Sequence[int], initial: Sequence[int], index: int) -> int | None:
    """Term of a linear recurrence when the characteristic roots are rational."""
    if len(coefficients) == 1:
        return int(initial[0] * (coefficients[0] ** index))
    if len(coefficients) != 2:
        return None
    first, second = coefficients
    discriminant = first * first + 4 * second
    root = _perfect_square(discriminant)
    if root is None or (first + root) % 2 != 0:
        return None
    left = _Fraction(first + root, 2)
    right = _Fraction(first - root, 2)
    a0 = _Fraction(initial[0])
    a1 = _Fraction(initial[1])
    if left == right:
        if left == 0:
            return 0 if index >= 2 else int(initial[index])
        slope = a1 / left - a0
        value = (a0 + slope * index) * (left**index)
    else:
        scale = (a1 - a0 * right) / (left - right)
        other = a0 - scale
        value = scale * (left**index) + other * (right**index)
    if value.denominator != 1:
        return None
    return int(value)


def recurrence_closed_form(coefficients: Sequence[int], initial: Sequence[int], index: int) -> int:
    """Term `index` by a rational closed form when one exists, otherwise by iteration."""
    if index < 0:
        raise ValueError("index must be >= 0")
    if len(coefficients) != len(initial):
        raise ValueError("coefficients and initial terms must have the same length")
    if not coefficients:
        raise ValueError("recurrence order must be positive")
    if index < len(initial):
        return initial[index]
    closed = _rational_term(coefficients, initial, index)
    if closed is not None:
        return closed
    return linear_recurrence(coefficients, initial, index + 1)[-1]


def rational_series(
    numerator: Sequence[int], denominator: Sequence[int], count: int
) -> tuple[int, ...] | tuple[tuple[int, int], ...]:
    """Power-series coefficients of a rational generating function, lowest degree first.

    Integer series stay integers. Otherwise each coefficient is a reduced (numerator, denominator).
    """
    if count < 0:
        raise ValueError("count must be >= 0")
    if not denominator or denominator[0] == 0:
        raise ValueError("denominator must have a non-zero constant term")
    num = [_Fraction(coef) for coef in numerator]
    den = [_Fraction(coef) for coef in denominator]
    series: list[_Fraction] = []
    for degree in range(count):
        acc = num[degree] if degree < len(num) else _Fraction(0)
        for lag in range(1, min(degree, len(den) - 1) + 1):
            acc -= den[lag] * series[degree - lag]
        series.append(acc / den[0])
    if all(coef.denominator == 1 for coef in series):
        return tuple(int(coef) for coef in series)
    return tuple((coef.numerator, coef.denominator) for coef in series)


def derangement_count(items: int) -> int:
    """Number of permutations with no fixed point."""
    if items < 0:
        raise ValueError("items must be >= 0")
    total = 0
    for omitted in range(items + 1):
        sign = 1 if omitted % 2 == 0 else -1
        total += sign * _factorial(items) // _factorial(omitted)
    return total


def stirling_second(items: int, boxes: int) -> int:
    """Stirling number of the second kind: partitions of `items` into `boxes` non-empty unlabeled sets."""
    if items < 0 or boxes < 0:
        raise ValueError("items and boxes must be >= 0")
    table = [[0 for _ in range(boxes + 1)] for _ in range(items + 1)]
    table[0][0] = 1
    for count in range(1, items + 1):
        for parts in range(1, min(count, boxes) + 1):
            table[count][parts] = parts * table[count - 1][parts] + table[count - 1][parts - 1]
    return table[items][boxes]
