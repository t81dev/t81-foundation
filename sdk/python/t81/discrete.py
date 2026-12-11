"""Original discrete mathematics on T81's balanced-ternary lattice.

The operations below are standard finite mathematics written for the
value set {-1, 0, +1} and for ordinary integers. They are an original
implementation. They do not reproduce exercises, examples, figures, or
wording from any textbook, including Kenneth H. Rosen, Discrete
Mathematics and Its Applications, 7th ed. (McGraw-Hill, 2012).

Coverage, by subject rather than by any book's numbering:

- propositional logic on the three-element chain
- finite predicates and quantifiers
- finite sets, functions, sequences, and integer matrices
- divisibility, gcd, and balanced-ternary numerals
- counting: factorials, permutations, combinations, pigeonholes
- relations and their closures
- simple graphs, reachability, components, bipartiteness, topological order, and the tree condition
- finite induction checks and recursive sequences

Not included: prose proofs, infinite-set arguments, generating-function
narratives, and cryptographic protocols.
"""

from __future__ import annotations

from collections import deque
from math import comb, factorial, perm
from typing import Callable, Hashable, Iterable, Sequence, TypeVar

Trit = int
Element = TypeVar("Element", bound=Hashable)

TRITS: tuple[Trit, ...] = (-1, 0, 1)


def _trit(value: int) -> Trit:
    if value not in TRITS:
        raise ValueError(f"trit must be -1, 0, or +1, got {value}")
    return value


def t_not(value: Trit) -> Trit:
    """Negation on the chain: -(-1) = +1, -0 = 0, -(+1) = -1."""
    return -_trit(value)


def t_and(left: Trit, right: Trit) -> Trit:
    """Meet (minimum) of two trits."""
    return min(_trit(left), _trit(right))


def t_or(left: Trit, right: Trit) -> Trit:
    """Join (maximum) of two trits."""
    return max(_trit(left), _trit(right))


def t_implies(antecedent: Trit, consequent: Trit) -> Trit:
    """Material implication expressed as or(not(antecedent), consequent)."""
    return t_or(t_not(antecedent), consequent)


def t_iff(left: Trit, right: Trit) -> Trit:
    """Biconditional: both directions of implication."""
    return t_and(t_implies(left, right), t_implies(right, left))


def t_xor(left: Trit, right: Trit) -> Trit:
    """Balanced difference wrapped into {-1, 0, +1}.

    This matches the scalar rule used by the runtime tritwise difference:
    wrap3(left - right) for trit-clamped operands.
    """
    delta = _trit(left) - _trit(right)
    if delta > 1:
        delta -= 3
    elif delta < -1:
        delta += 3
    return delta


def truth_table(arity: int) -> tuple[tuple[Trit, ...], ...]:
    """Every assignment of `arity` trits, in lexicographic order."""
    if arity < 0:
        raise ValueError("arity must be >= 0")
    rows: list[tuple[Trit, ...]] = [()]
    for _ in range(arity):
        rows = [row + (trit,) for row in rows for trit in TRITS]
    return tuple(rows)


def logically_equivalent(
    left: Callable[..., Trit],
    right: Callable[..., Trit],
    arity: int,
) -> bool:
    """True when two formulas agree on every trit assignment."""
    for row in truth_table(arity):
        if left(*row) != right(*row):
            return False
    return True


def forall(values: Iterable[Trit]) -> Trit:
    """Finite universal quantifier: -1 if any deny, else 0 if any defer, else +1."""
    saw_zero = False
    seen = False
    for value in values:
        seen = True
        trit = _trit(value)
        if trit == -1:
            return -1
        if trit == 0:
            saw_zero = True
    if not seen:
        return 1
    return 0 if saw_zero else 1


def exists(values: Iterable[Trit]) -> Trit:
    """Finite existential quantifier: +1 if any allow, else 0 if any defer, else -1."""
    saw_zero = False
    seen = False
    for value in values:
        seen = True
        trit = _trit(value)
        if trit == 1:
            return 1
        if trit == 0:
            saw_zero = True
    if not seen:
        return -1
    return 0 if saw_zero else -1


def set_union(left: Iterable[Element], right: Iterable[Element]) -> frozenset[Element]:
    return frozenset(left) | frozenset(right)


def set_intersection(left: Iterable[Element], right: Iterable[Element]) -> frozenset[Element]:
    return frozenset(left) & frozenset(right)


def set_difference(left: Iterable[Element], right: Iterable[Element]) -> frozenset[Element]:
    return frozenset(left) - frozenset(right)


def set_symmetric_difference(
    left: Iterable[Element], right: Iterable[Element]
) -> frozenset[Element]:
    return frozenset(left) ^ frozenset(right)


def set_complement(universe: Iterable[Element], subset: Iterable[Element]) -> frozenset[Element]:
    universe_set = frozenset(universe)
    subset_set = frozenset(subset)
    if not subset_set <= universe_set:
        raise ValueError("subset is not contained in the universe")
    return universe_set - subset_set


def power_set(elements: Iterable[Element], *, limit: int = 12) -> frozenset[frozenset[Element]]:
    """All subsets. Refuses universes larger than `limit` elements."""
    items = tuple(dict.fromkeys(elements))
    if len(items) > limit:
        raise ValueError(f"power set limited to {limit} elements")
    subsets: list[frozenset[Element]] = [frozenset()]
    for item in items:
        subsets.extend(existing | {item} for existing in tuple(subsets))
    return frozenset(subsets)


def is_injective(
    domain: Iterable[Element],
    mapping: Callable[[Element], Hashable],
) -> bool:
    images: set[Hashable] = set()
    for item in domain:
        image = mapping(item)
        if image in images:
            return False
        images.add(image)
    return True


def is_surjective(
    domain: Iterable[Element],
    codomain: Iterable[Hashable],
    mapping: Callable[[Element], Hashable],
) -> bool:
    return set(codomain) <= {mapping(item) for item in domain}


def is_bijective(
    domain: Iterable[Element],
    codomain: Iterable[Hashable],
    mapping: Callable[[Element], Hashable],
) -> bool:
    domain_list = list(domain)
    codomain_set = set(codomain)
    if len(domain_list) != len(codomain_set):
        return False
    return is_injective(domain_list, mapping) and is_surjective(domain_list, codomain_set, mapping)


def image(domain: Iterable[Element], mapping: Callable[[Element], Element]) -> frozenset[Element]:
    return frozenset(mapping(item) for item in domain)


def compose(
    outer: Callable[[Element], Element],
    inner: Callable[[Element], Element],
) -> Callable[[Element], Element]:
    def composed(value: Element) -> Element:
        return outer(inner(value))

    return composed


def to_balanced(value: int) -> tuple[Trit, ...]:
    """Balanced-ternary digits, least significant trit first. 0 is (0,)."""
    if value == 0:
        return (0,)
    digits: list[Trit] = []
    number = value
    while number != 0:
        number, remainder = divmod(number, 3)
        if remainder == 2:
            digits.append(-1)
            number += 1
        elif remainder == -2:
            digits.append(1)
            number -= 1
        else:
            digits.append(remainder)
    return tuple(digits)


def from_balanced(digits: Sequence[Trit]) -> int:
    total = 0
    place = 1
    for digit in digits:
        total += _trit(digit) * place
        place *= 3
    return total


def summation(values: Iterable[int]) -> int:
    return sum(values)


def arithmetic_series(first: int, count: int, difference: int) -> int:
    """Sum of `count` terms starting at `first` with common difference."""
    if count < 0:
        raise ValueError("count must be >= 0")
    return count * (2 * first + (count - 1) * difference) // 2


def gcd(left: int, right: int) -> int:
    """Non-negative greatest common divisor."""
    a, b = abs(left), abs(right)
    while b:
        a, b = b, a % b
    return a


def lcm(left: int, right: int) -> int:
    if left == 0 or right == 0:
        return 0
    return abs(left // gcd(left, right) * right)


def modular_inverse(value: int, modulus: int) -> int:
    """Inverse of `value` modulo `modulus`. Requires gcd(value, modulus) == 1."""
    if modulus <= 0:
        raise ValueError("modulus must be positive")
    remainder = value % modulus
    if gcd(remainder, modulus) != 1:
        raise ValueError("value has no inverse modulo modulus")
    # Extended Euclid.
    old_r, r = remainder, modulus
    old_s, s = 1, 0
    while r:
        quotient = old_r // r
        old_r, r = r, old_r - quotient * r
        old_s, s = s, old_s - quotient * s
    return old_s % modulus


def permutations(population: int, chosen: int) -> int:
    if population < 0 or chosen < 0 or chosen > population:
        raise ValueError("require 0 <= chosen <= population")
    return perm(population, chosen)


def combinations(population: int, chosen: int) -> int:
    if population < 0 or chosen < 0 or chosen > population:
        raise ValueError("require 0 <= chosen <= population")
    return comb(population, chosen)


def factorial_count(count: int) -> int:
    if count < 0:
        raise ValueError("count must be >= 0")
    return factorial(count)


def pigeonhole_minimum(items: int, holes: int) -> int:
    """Smallest number that one hole must hold when `items` are placed in `holes`."""
    if items < 0 or holes <= 0:
        raise ValueError("items must be >= 0 and holes must be > 0")
    return (items + holes - 1) // holes


def forces_shared_hole(items: int, holes: int) -> bool:
    """True when at least one hole must contain two or more items."""
    if items < 0 or holes <= 0:
        raise ValueError("items must be >= 0 and holes must be > 0")
    return items > holes


Matrix = tuple[tuple[int, ...], ...]


def _matrix(rows: Sequence[Sequence[int]]) -> Matrix:
    if not rows:
        raise ValueError("matrix must have at least one row")
    width = len(rows[0])
    if width == 0 or any(len(row) != width for row in rows):
        raise ValueError("matrix rows must be non-empty and the same width")
    return tuple(tuple(int(entry) for entry in row) for row in rows)


def matrix_add(left: Sequence[Sequence[int]], right: Sequence[Sequence[int]]) -> Matrix:
    a, b = _matrix(left), _matrix(right)
    if len(a) != len(b) or len(a[0]) != len(b[0]):
        raise ValueError("matrix sizes differ")
    return tuple(
        tuple(a[row][col] + b[row][col] for col in range(len(a[0])))
        for row in range(len(a))
    )


def matrix_multiply(left: Sequence[Sequence[int]], right: Sequence[Sequence[int]]) -> Matrix:
    a, b = _matrix(left), _matrix(right)
    if len(a[0]) != len(b):
        raise ValueError("inner matrix dimensions differ")
    return tuple(
        tuple(sum(a[row][k] * b[k][col] for k in range(len(b))) for col in range(len(b[0])))
        for row in range(len(a))
    )


def trit_matrix_multiply(left: Sequence[Sequence[Trit]], right: Sequence[Sequence[Trit]]) -> Matrix:
    """Lattice product: entry is the join of pairwise meets, the and/or matrix product."""
    a, b = _matrix(left), _matrix(right)
    if len(a[0]) != len(b):
        raise ValueError("inner matrix dimensions differ")
    for row in a:
        for entry in row:
            _trit(entry)
    for row in b:
        for entry in row:
            _trit(entry)
    product: list[tuple[int, ...]] = []
    for row in range(len(a)):
        built: list[int] = []
        for col in range(len(b[0])):
            acc = -1
            for k in range(len(b)):
                acc = t_or(acc, t_and(a[row][k], b[k][col]))
            built.append(acc)
        product.append(tuple(built))
    return tuple(product)


Relation = frozenset[tuple[Element, Element]]


def relation(pairs: Iterable[tuple[Element, Element]]) -> Relation[Element]:
    return frozenset(pairs)


def is_reflexive(domain: Iterable[Element], pairs: Relation[Element]) -> bool:
    return all((item, item) in pairs for item in domain)


def is_symmetric(pairs: Relation[Element]) -> bool:
    return all((right, left) in pairs for left, right in pairs)


def is_antisymmetric(pairs: Relation[Element]) -> bool:
    return all(left == right or (right, left) not in pairs for left, right in pairs)


def is_transitive(pairs: Relation[Element]) -> bool:
    return all(
        (left, right) in pairs
        for a, b in pairs
        for c, right in pairs
        if b == c
        for left in (a,)
    )


def reflexive_closure(domain: Iterable[Element], pairs: Relation[Element]) -> Relation[Element]:
    return pairs | {(item, item) for item in domain}


def symmetric_closure(pairs: Relation[Element]) -> Relation[Element]:
    return pairs | {(right, left) for left, right in pairs}


def transitive_closure(pairs: Relation[Element]) -> Relation[Element]:
    """Warshall closure on the elements that appear in `pairs`."""
    nodes = tuple(dict.fromkeys(node for pair in pairs for node in pair))
    index = {node: position for position, node in enumerate(nodes)}
    size = len(nodes)
    reach = [[False] * size for _ in range(size)]
    for left, right in pairs:
        reach[index[left]][index[right]] = True
    for mid in range(size):
        for src in range(size):
            if reach[src][mid]:
                for dst in range(size):
                    reach[src][dst] = reach[src][dst] or reach[mid][dst]
    closed = {(nodes[src], nodes[dst]) for src in range(size) for dst in range(size) if reach[src][dst]}
    return frozenset(closed)


def is_equivalence(domain: Iterable[Element], pairs: Relation[Element]) -> bool:
    return is_reflexive(domain, pairs) and is_symmetric(pairs) and is_transitive(pairs)


def equivalence_classes(domain: Iterable[Element], pairs: Relation[Element]) -> frozenset[frozenset[Element]]:
    if not is_equivalence(domain, pairs):
        raise ValueError("relation is not an equivalence on the domain")
    remaining = set(domain)
    classes: list[frozenset[Element]] = []
    while remaining:
        seed = remaining.pop()
        members = {item for item in remaining if (seed, item) in pairs}
        members.add(seed)
        remaining -= members
        classes.append(frozenset(members))
    return frozenset(classes)


class Graph:
    """Finite simple graph. Undirected edges are stored as ordered pairs with left <= right by repr."""

    def __init__(self, nodes: Iterable[Element], edges: Iterable[tuple[Element, Element]], *, directed: bool = False):
        self.nodes: frozenset[Element] = frozenset(nodes)
        self.directed = directed
        stored: set[tuple[Element, Element]] = set()
        for left, right in edges:
            if left not in self.nodes or right not in self.nodes:
                raise ValueError("edge endpoint is not in the node set")
            if left == right:
                raise ValueError("simple graph rejects loops")
            if directed:
                stored.add((left, right))
            else:
                stored.add((left, right) if repr(left) <= repr(right) else (right, left))
        self.edges: frozenset[tuple[Element, Element]] = frozenset(stored)

    def neighbors(self, node: Element) -> frozenset[Element]:
        if node not in self.nodes:
            raise ValueError("node is not in the graph")
        found: set[Element] = set()
        for left, right in self.edges:
            if left == node:
                found.add(right)
            elif not self.directed and right == node:
                found.add(left)
        return frozenset(found)

    def degree(self, node: Element) -> int:
        if self.directed:
            outbound = sum(1 for left, _ in self.edges if left == node)
            inbound = sum(1 for _, right in self.edges if right == node)
            return outbound + inbound
        return len(self.neighbors(node))

    def reachable(self, start: Element) -> frozenset[Element]:
        if start not in self.nodes:
            raise ValueError("node is not in the graph")
        seen = {start}
        queue: deque[Element] = deque([start])
        while queue:
            current = queue.popleft()
            for nxt in self.neighbors(current):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
        return frozenset(seen)

    def path_exists(self, start: Element, goal: Element) -> bool:
        return goal in self.reachable(start)

    def connected_components(self) -> frozenset[frozenset[Element]]:
        if self.directed:
            raise ValueError("components are defined here for undirected graphs")
        remaining = set(self.nodes)
        components: list[frozenset[Element]] = []
        while remaining:
            start = next(iter(remaining))
            component = self.reachable(start)
            components.append(component)
            remaining -= component
        return frozenset(components)

    def is_tree(self) -> bool:
        """An undirected tree: connected, and one fewer edge than nodes. Empty graph is not a tree."""
        if self.directed or not self.nodes:
            return False
        if len(self.connected_components()) != 1:
            return False
        return len(self.edges) == len(self.nodes) - 1

    def is_bipartite(self) -> bool:
        """True when nodes can be colored with two colors and no edge is monochrome."""
        if self.directed:
            raise ValueError("bipartiteness is checked on the underlying undirected graph")
        color: dict[Element, int] = {}
        for start in self.nodes:
            if start in color:
                continue
            color[start] = 0
            queue: deque[Element] = deque([start])
            while queue:
                current = queue.popleft()
                for nxt in self.neighbors(current):
                    if nxt not in color:
                        color[nxt] = 1 - color[current]
                        queue.append(nxt)
                    elif color[nxt] == color[current]:
                        return False
        return True

    def topological_order(self) -> tuple[Element, ...]:
        """A linear order of a directed acyclic graph. Refuses cycles and undirected graphs."""
        if not self.directed:
            raise ValueError("topological order requires a directed graph")
        indegree = {node: 0 for node in self.nodes}
        for _left, right in self.edges:
            indegree[right] += 1
        ready = sorted((node for node, degree in indegree.items() if degree == 0), key=repr)
        order: list[Element] = []
        while ready:
            current = ready.pop(0)
            order.append(current)
            for nxt in sorted(self.neighbors(current), key=repr):
                indegree[nxt] -= 1
                if indegree[nxt] == 0:
                    ready.append(nxt)
                    ready.sort(key=repr)
        if len(order) != len(self.nodes):
            raise ValueError("directed graph contains a cycle")
        return tuple(order)


def induction_holds(predicate: Callable[[int], bool], steps: int) -> bool:
    """Check P(0) and P(k) -> P(k + 1) for k = 0 .. steps-1.

    This verifies a finite induction chain. It is not a general proof.
    """
    if steps < 0:
        raise ValueError("steps must be >= 0")
    if not predicate(0):
        return False
    for k in range(steps):
        if predicate(k) and not predicate(k + 1):
            return False
    return True


def recursive_sequence(seed: int, steps: int, step: Callable[[int, int], int]) -> tuple[int, ...]:
    """a(0) = seed, a(n) = step(n, a(n - 1)) for n = 1 .. steps."""
    if steps < 0:
        raise ValueError("steps must be >= 0")
    values = [seed]
    for n in range(1, steps + 1):
        values.append(step(n, values[-1]))
    return tuple(values)
