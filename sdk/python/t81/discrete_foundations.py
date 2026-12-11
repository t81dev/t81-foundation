"""Finite sets, series, matrices, growth classes, search, sort, and induction checks."""

from __future__ import annotations

from typing import Callable, Hashable, Iterable, Sequence, TypeVar

Element = TypeVar("Element", bound=Hashable)
Matrix = tuple[tuple[int, ...], ...]

GROWTH_CLASSES: tuple[str, ...] = (
    "constant",
    "logarithmic",
    "linear",
    "n_log_n",
    "quadratic",
    "cubic",
    "exponential",
)


def cardinality(elements: Iterable[Hashable]) -> int:
    """Number of distinct elements."""
    return len(frozenset(elements))


def same_cardinality(left: Iterable[Hashable], right: Iterable[Hashable]) -> bool:
    """True when two finite sets have the same number of distinct elements."""
    return cardinality(left) == cardinality(right)


def is_subset(left: Iterable[Hashable], right: Iterable[Hashable]) -> bool:
    return frozenset(left) <= frozenset(right)


def sets_equal(left: Iterable[Hashable], right: Iterable[Hashable]) -> bool:
    return frozenset(left) == frozenset(right)


def cartesian_product(*collections: Iterable[Hashable]) -> frozenset[tuple[Hashable, ...]]:
    """Cartesian product. An empty argument list yields one empty tuple."""
    pools = [tuple(dict.fromkeys(collection)) for collection in collections]
    rows: list[tuple[Hashable, ...]] = [()]
    for pool in pools:
        rows = [row + (item,) for row in rows for item in pool]
    return frozenset(rows)


def geometric_series(first: int, ratio: int, count: int) -> int:
    """Sum of `count` integer terms: first, first*ratio, first*ratio**2, ..."""
    if count < 0:
        raise ValueError("count must be >= 0")
    total = 0
    term = first
    for _ in range(count):
        total += term
        term *= ratio
    return total


def _matrix(rows: Sequence[Sequence[int]]) -> Matrix:
    if not rows:
        raise ValueError("matrix must have at least one row")
    width = len(rows[0])
    if width == 0 or any(len(row) != width for row in rows):
        raise ValueError("matrix rows must be non-empty and the same width")
    return tuple(tuple(int(entry) for entry in row) for row in rows)


def matrix_transpose(rows: Sequence[Sequence[int]]) -> Matrix:
    matrix = _matrix(rows)
    return tuple(
        tuple(matrix[row][col] for row in range(len(matrix))) for col in range(len(matrix[0]))
    )


def identity_matrix(size: int) -> Matrix:
    if size <= 0:
        raise ValueError("size must be positive")
    return tuple(tuple(1 if row == col else 0 for col in range(size)) for row in range(size))


def _multiply(left: Matrix, right: Matrix) -> Matrix:
    if len(left[0]) != len(right):
        raise ValueError("inner matrix dimensions differ")
    return tuple(
        tuple(sum(left[row][k] * right[k][col] for k in range(len(right))) for col in range(len(right[0])))
        for row in range(len(left))
    )


def matrix_power(rows: Sequence[Sequence[int]], exponent: int) -> Matrix:
    """Non-negative integer power of a square matrix. The zero power is the identity."""
    if exponent < 0:
        raise ValueError("exponent must be >= 0")
    matrix = _matrix(rows)
    if len(matrix) != len(matrix[0]):
        raise ValueError("matrix must be square")
    if exponent == 0:
        return identity_matrix(len(matrix))
    result = identity_matrix(len(matrix))
    base = matrix
    power = exponent
    while power:
        if power & 1:
            result = _multiply(result, base)
        base = _multiply(base, base)
        power >>= 1
    return result


def boolean_matrix_multiply(left: Sequence[Sequence[int]], right: Sequence[Sequence[int]]) -> Matrix:
    """Boolean product: entry is the OR of pairwise ANDs. Entries must be 0 or 1."""
    a, b = _matrix(left), _matrix(right)
    if len(a[0]) != len(b):
        raise ValueError("inner matrix dimensions differ")
    for matrix in (a, b):
        for row in matrix:
            for entry in row:
                if entry not in (0, 1):
                    raise ValueError("Boolean matrix entries must be 0 or 1")
    product: list[tuple[int, ...]] = []
    for row in range(len(a)):
        built: list[int] = []
        for col in range(len(b[0])):
            acc = 0
            for k in range(len(b)):
                acc |= a[row][k] & b[k][col]
            built.append(acc)
        product.append(tuple(built))
    return tuple(product)


def grows_at_least_as_fast(left: str, right: str) -> bool:
    """True when the named class `left` is at least as fast-growing as `right`."""
    if left not in GROWTH_CLASSES or right not in GROWTH_CLASSES:
        raise ValueError(f"growth class must be one of {GROWTH_CLASSES}")
    return GROWTH_CLASSES.index(left) >= GROWTH_CLASSES.index(right)


def step_count_within(steps: int, budget: int) -> bool:
    """True when a measured step count fits in a budget."""
    if steps < 0 or budget < 0:
        raise ValueError("steps and budget must be >= 0")
    return steps <= budget


def linear_search(items: Sequence[Element], target: Element) -> tuple[int | None, int]:
    """Return (index or None, comparisons)."""
    comparisons = 0
    for index, item in enumerate(items):
        comparisons += 1
        if item == target:
            return index, comparisons
    return None, comparisons


def binary_search(items: Sequence[Element], target: Element) -> tuple[int | None, int]:
    """Binary search on a sorted sequence. Return (index or None, comparisons)."""
    lo = 0
    hi = len(items)
    comparisons = 0
    while lo < hi:
        mid = (lo + hi) // 2
        comparisons += 1
        if items[mid] == target:
            return mid, comparisons
        if items[mid] < target:  # type: ignore[operator]
            lo = mid + 1
        else:
            hi = mid
    return None, comparisons


def insertion_sort(values: Sequence[Element]) -> tuple[tuple[Element, ...], int]:
    """Return (sorted copy, comparisons)."""
    items = list(values)
    comparisons = 0
    for index in range(1, len(items)):
        current = items[index]
        slot = index - 1
        while slot >= 0:
            comparisons += 1
            if items[slot] <= current:  # type: ignore[operator]
                break
            items[slot + 1] = items[slot]
            slot -= 1
        items[slot + 1] = current
    return tuple(items), comparisons


def mergesort(values: Sequence[Element]) -> tuple[tuple[Element, ...], int]:
    """Return (sorted copy, comparisons) from a divide-and-conquer mergesort."""
    comparisons = 0

    def sort(seq: list[Element]) -> list[Element]:
        nonlocal comparisons
        if len(seq) <= 1:
            return seq
        mid = len(seq) // 2
        left = sort(seq[:mid])
        right = sort(seq[mid:])
        merged: list[Element] = []
        i = 0
        j = 0
        while i < len(left) and j < len(right):
            comparisons += 1
            if left[i] <= right[j]:  # type: ignore[operator]
                merged.append(left[i])
                i += 1
            else:
                merged.append(right[j])
                j += 1
        merged.extend(left[i:])
        merged.extend(right[j:])
        return merged

    return tuple(sort(list(values))), comparisons


def recursive_factorial(count: int) -> int:
    if count < 0 or count > 1000:
        raise ValueError("count must be between 0 and 1000")
    if count <= 1:
        return 1
    return count * recursive_factorial(count - 1)


def recursive_gcd(left: int, right: int) -> int:
    left, right = abs(left), abs(right)
    if right == 0:
        return left
    return recursive_gcd(right, left % right)


def strong_induction_holds(predicate: Callable[[int], bool], steps: int) -> bool:
    """Check P(0) and, for each k < steps, (P(0)∧...∧P(k)) → P(k+1)."""
    if steps < 0:
        raise ValueError("steps must be >= 0")
    if not predicate(0):
        return False
    for k in range(steps):
        if all(predicate(i) for i in range(k + 1)) and not predicate(k + 1):
            return False
    return True


def least_element(values: Iterable[int]) -> int:
    items = list(values)
    if not items:
        raise ValueError("a least element requires a non-empty finite set")
    return min(items)


def invariant_holds(states: Iterable[object], invariant: Callable[[object], bool]) -> bool:
    """True when `invariant` accepts every recorded state."""
    return all(bool(invariant(state)) for state in states)


def partial_correctness(
    pre_state: object,
    states: Sequence[object],
    invariant: Callable[[object], bool],
    post: Callable[[object], bool],
) -> bool:
    """True when the invariant holds on the start and every recorded state, and the postcondition holds at the end."""
    if not states:
        raise ValueError("partial correctness requires at least one recorded state")
    if not invariant(pre_state) or not invariant_holds(states, invariant):
        return False
    return bool(post(states[-1]))


def big_o_witness(
    left: Callable[[int], int],
    right: Callable[[int], int],
    start: int,
    stop: int,
    *,
    c_limit: int = 1_000_000,
) -> tuple[int, int] | None:
    """A witness (C, n0) for |left(n)| <= C |right(n)| on start..stop, or None.

    This is the finite form of the big-O definition on a closed integer interval.
    """
    if stop < start or start < 0:
        raise ValueError("require 0 <= start <= stop")
    needed = 0
    for value in range(start, stop + 1):
        numerator = abs(left(value))
        denominator = abs(right(value))
        if denominator == 0:
            if numerator != 0:
                return None
            continue
        needed = max(needed, (numerator + denominator - 1) // denominator)
    if needed > c_limit:
        return None
    return needed, start


def big_theta_witness(
    left: Callable[[int], int],
    right: Callable[[int], int],
    start: int,
    stop: int,
) -> tuple[tuple[int, int], tuple[int, int]] | None:
    """Witnesses that left and right bound each other on start..stop."""
    forward = big_o_witness(left, right, start, stop)
    backward = big_o_witness(right, left, start, stop)
    if forward is None or backward is None:
        return None
    return forward, backward


def master_theorem(branches: int, shrink: int, polynomial_degree: int) -> tuple[str, int, int]:
    """Classify T(n) = branches * T(n/shrink) + Theta(n**polynomial_degree).

    Returns ("case1", branches, shrink) for Theta(n**log_shrink(branches)),
    ("case2", polynomial_degree, 1) for Theta(n**k log n), or
    ("case3", polynomial_degree, 1) for Theta(n**k).
    """
    if branches < 1 or shrink < 2 or polynomial_degree < 0:
        raise ValueError("require branches >= 1, shrink >= 2, and degree >= 0")
    critical = shrink**polynomial_degree
    if branches > critical:
        return ("case1", branches, shrink)
    if branches == critical:
        return ("case2", polynomial_degree, 1)
    return ("case3", polynomial_degree, 1)


def while_invariant(
    state: object,
    guard: Callable[[object], bool],
    body: Callable[[object], object],
    invariant: Callable[[object], bool],
    *,
    limit: int = 1000,
) -> bool:
    """Run a loop and require `invariant` before and after every iteration."""
    if limit < 0:
        raise ValueError("limit must be >= 0")
    steps = 0
    while guard(state):
        if not invariant(state):
            return False
        if steps >= limit:
            raise ValueError("loop exceeded the step limit")
        state = body(state)
        steps += 1
        if not invariant(state):
            return False
    return True
