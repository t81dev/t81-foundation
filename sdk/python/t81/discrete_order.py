"""n-ary relations, relation matrices, and partial orders on finite carriers."""

from __future__ import annotations

from typing import Callable, Hashable, Iterable, Sequence, TypeVar

Element = TypeVar("Element", bound=Hashable)
Pair = tuple[Element, Element]


def project_relation(rows: Iterable[Sequence[Element]], indexes: Sequence[int]) -> frozenset[tuple[Element, ...]]:
    """Project an n-ary relation onto the given column indexes."""
    projected = []
    for row in rows:
        try:
            projected.append(tuple(row[index] for index in indexes))
        except IndexError as exc:
            raise ValueError("column index is outside the row") from exc
    return frozenset(projected)


def compose_relations(left: Iterable[Pair[Element]], right: Iterable[Pair[Element]]) -> frozenset[Pair[Element]]:
    """(a, c) is present when some b has (a, b) on the left and (b, c) on the right."""
    by_mid: dict[Element, set[Element]] = {}
    for mid, dest in right:
        by_mid.setdefault(mid, set()).add(dest)
    composed: set[Pair[Element]] = set()
    for src, mid in left:
        for dest in by_mid.get(mid, ()):
            composed.add((src, dest))
    return frozenset(composed)


def relation_matrix(domain: Iterable[Element], pairs: Iterable[Pair[Element]]) -> tuple[tuple[int, ...], ...]:
    """0/1 matrix of a binary relation in the order of first appearance in `domain`."""
    order = tuple(dict.fromkeys(domain))
    index = {item: pos for pos, item in enumerate(order)}
    grid = [[0] * len(order) for _ in order]
    for src, dst in pairs:
        if src not in index or dst not in index:
            raise ValueError("relation endpoint is not in the domain")
        grid[index[src]][index[dst]] = 1
    return tuple(tuple(row) for row in grid)


def _pair_set(pairs: Iterable[Pair[Element]]) -> set[Pair[Element]]:
    return set(pairs)


def is_partial_order(domain: Iterable[Element], pairs: Iterable[Pair[Element]]) -> bool:
    """Reflexive, antisymmetric, and transitive on a finite domain."""
    carrier = tuple(dict.fromkeys(domain))
    relation = _pair_set(pairs)
    for item in carrier:
        if (item, item) not in relation:
            return False
    for src, dst in relation:
        if src != dst and (dst, src) in relation:
            return False
    for a, b in relation:
        for c_src, c_dst in relation:
            if b == c_src and (a, c_dst) not in relation:
                return False
    return True


def is_total_order(domain: Iterable[Element], pairs: Iterable[Pair[Element]]) -> bool:
    carrier = tuple(dict.fromkeys(domain))
    relation = _pair_set(pairs)
    if not is_partial_order(carrier, relation):
        return False
    for index, left in enumerate(carrier):
        for right in carrier[index + 1 :]:
            if (left, right) not in relation and (right, left) not in relation:
                return False
    return True


def covers(domain: Iterable[Element], pairs: Iterable[Pair[Element]]) -> frozenset[Pair[Element]]:
    """Covering pairs of a partial order: a < b with nothing strictly between them."""
    carrier = tuple(dict.fromkeys(domain))
    relation = _pair_set(pairs)
    if not is_partial_order(carrier, relation):
        raise ValueError("covers require a partial order")
    covered: set[Pair[Element]] = set()
    for src, dst in relation:
        if src == dst:
            continue
        between = False
        for mid in carrier:
            if mid == src or mid == dst:
                continue
            if (src, mid) in relation and (mid, dst) in relation:
                between = True
                break
        if not between:
            covered.add((src, dst))
    return frozenset(covered)


def minimal_elements(domain: Iterable[Element], pairs: Iterable[Pair[Element]]) -> frozenset[Element]:
    carrier = tuple(dict.fromkeys(domain))
    relation = _pair_set(pairs)
    return frozenset(
        item
        for item in carrier
        if not any(other != item and (other, item) in relation for other in carrier)
    )


def maximal_elements(domain: Iterable[Element], pairs: Iterable[Pair[Element]]) -> frozenset[Element]:
    carrier = tuple(dict.fromkeys(domain))
    relation = _pair_set(pairs)
    return frozenset(
        item
        for item in carrier
        if not any(other != item and (item, other) in relation for other in carrier)
    )


def select_relation(
    rows: Iterable[Sequence[Element]], predicate: Callable[[tuple[Element, ...]], bool]
) -> frozenset[tuple[Element, ...]]:
    """Rows that satisfy `predicate`."""
    chosen = []
    for row in rows:
        parsed = tuple(row)
        if predicate(parsed):
            chosen.append(parsed)
    return frozenset(chosen)


def equijoin(
    left_rows: Iterable[Sequence[Element]],
    left_index: int,
    right_rows: Iterable[Sequence[Element]],
    right_index: int,
) -> frozenset[tuple[Element, ...]]:
    """Concatenated rows whose chosen columns are equal."""
    joined = []
    for left in left_rows:
        for right in right_rows:
            if left[left_index] == right[right_index]:
                joined.append(tuple(left) + tuple(right))
    return frozenset(joined)


def _bounds(domain: Iterable[Element], pairs: Iterable[Pair[Element]], left: Element, right: Element, lower: bool) -> Element | None:
    carrier = tuple(dict.fromkeys(domain))
    relation = _pair_set(pairs)
    if lower:
        candidates = [item for item in carrier if (item, left) in relation and (item, right) in relation]
        greatest = [item for item in candidates if all((other, item) in relation for other in candidates)]
    else:
        candidates = [item for item in carrier if (left, item) in relation and (right, item) in relation]
        greatest = [item for item in candidates if all((item, other) in relation for other in candidates)]
    if len(greatest) != 1:
        return None
    return greatest[0]


def meet(domain: Iterable[Element], pairs: Iterable[Pair[Element]], left: Element, right: Element) -> Element | None:
    """Greatest lower bound, or None when the pair has none."""
    return _bounds(domain, pairs, left, right, True)


def join(domain: Iterable[Element], pairs: Iterable[Pair[Element]], left: Element, right: Element) -> Element | None:
    """Least upper bound, or None when the pair has none."""
    return _bounds(domain, pairs, left, right, False)


def is_lattice(domain: Iterable[Element], pairs: Iterable[Pair[Element]]) -> bool:
    """True when every pair of a finite partial order has a meet and a join."""
    carrier = tuple(dict.fromkeys(domain))
    if not is_partial_order(carrier, pairs):
        return False
    for index, left in enumerate(carrier):
        for right in carrier[index:]:
            if meet(carrier, pairs, left, right) is None or join(carrier, pairs, left, right) is None:
                return False
    return True


def linear_extension(domain: Iterable[Element], pairs: Iterable[Pair[Element]]) -> tuple[Element, ...]:
    """One linear extension of a finite partial order, ties broken by repr."""
    carrier = list(dict.fromkeys(domain))
    relation = _pair_set(pairs)
    if not is_partial_order(carrier, relation):
        raise ValueError("linear extension requires a partial order")
    successors: dict[Element, list[Element]] = {item: [] for item in carrier}
    indegree = {item: 0 for item in carrier}
    for src, dst in relation:
        if src == dst:
            continue
        successors[src].append(dst)
        indegree[dst] += 1
    ready = sorted((item for item, degree in indegree.items() if degree == 0), key=repr)
    order: list[Element] = []
    while ready:
        current = ready.pop(0)
        order.append(current)
        for nxt in sorted(successors[current], key=repr):
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                ready.append(nxt)
                ready.sort(key=repr)
    if len(order) != len(carrier):
        raise ValueError("relation contains a cycle")
    return tuple(order)
