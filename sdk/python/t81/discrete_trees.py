"""Rooted trees, traversals, expression trees, and spanning trees."""

from __future__ import annotations

import heapq
from collections import deque
from typing import Callable, Hashable, Mapping, Sequence, TypeVar

Element = TypeVar("Element", bound=Hashable)


class RootedTree:
    """A finite rooted tree given by the children of each node."""

    def __init__(self, children: Mapping[Element, Sequence[Element]], root: Element):
        self.root = root
        self.children: dict[Element, tuple[Element, ...]] = {
            node: tuple(kids) for node, kids in children.items()
        }
        if root not in self.children:
            self.children[root] = ()
        seen: set[Element] = set()
        stack = [root]
        while stack:
            node = stack.pop()
            if node in seen:
                raise ValueError("rooted tree contains a cycle or a repeated child")
            seen.add(node)
            for child in self.children.get(node, ()):
                stack.append(child)
                self.children.setdefault(child, ())
        parents: dict[Element, Element] = {}
        for node, kids in self.children.items():
            for child in kids:
                if child in parents:
                    raise ValueError("a node has two parents")
                parents[child] = node
        if seen != set(self.children):
            raise ValueError("a node is not reachable from the root")

    def preorder(self) -> tuple[Element, ...]:
        order: list[Element] = []

        def walk(node: Element) -> None:
            order.append(node)
            for child in self.children.get(node, ()):
                walk(child)

        walk(self.root)
        return tuple(order)

    def postorder(self) -> tuple[Element, ...]:
        order: list[Element] = []

        def walk(node: Element) -> None:
            for child in self.children.get(node, ()):
                walk(child)
            order.append(node)

        walk(self.root)
        return tuple(order)

    def level_order(self) -> tuple[Element, ...]:
        order: list[Element] = []
        queue: deque[Element] = deque([self.root])
        while queue:
            node = queue.popleft()
            order.append(node)
            queue.extend(self.children.get(node, ()))
        return tuple(order)

    def inorder(self) -> tuple[Element, ...]:
        """Inorder of a binary tree. A node may have 0, 1, or 2 children."""

        def walk(node: Element) -> tuple[Element, ...]:
            kids = self.children.get(node, ())
            if len(kids) > 2:
                raise ValueError("inorder requires at most two children")
            left = walk(kids[0]) if kids else ()
            right = walk(kids[1]) if len(kids) == 2 else ()
            return left + (node,) + right

        return walk(self.root)

    def height(self) -> int:
        def walk(node: Element) -> int:
            kids = self.children.get(node, ())
            if not kids:
                return 0
            return 1 + max(walk(child) for child in kids)

        return walk(self.root)


def tree_preorder(tree: RootedTree) -> tuple[object, ...]:
    return tree.preorder()


def eval_expression(node: tuple) -> int:
    """Evaluate a binary expression tree of ('const', n), ('+', left, right), or ('*', left, right)."""
    if not node:
        raise ValueError("empty expression")
    kind = node[0]
    if kind == "const":
        if len(node) != 2 or not isinstance(node[1], int):
            raise ValueError("const node must be ('const', int)")
        return node[1]
    if kind in ("+", "*"):
        if len(node) != 3:
            raise ValueError("operator node must have two children")
        left = eval_expression(node[1])
        right = eval_expression(node[2])
        return left + right if kind == "+" else left * right
    raise ValueError(f"unknown expression node {kind!r}")


def structural_induction_holds(tree: RootedTree, predicate: Callable[[Hashable], bool]) -> bool:
    """True when `predicate` holds at every node, checked from the leaves upward."""

    def walk(node: Hashable) -> bool:
        children_hold = all(walk(child) for child in tree.children.get(node, ()))
        return children_hold and bool(predicate(node))

    return walk(tree.root)


def huffman_code(weights: Sequence[tuple[Hashable, int]]) -> dict[Hashable, str]:
    """Prefix-free binary codes. Higher weight never receives a longer code than a lighter symbol."""
    if not weights:
        return {}
    symbols = []
    for symbol, weight in weights:
        if weight <= 0:
            raise ValueError("Huffman weights must be positive")
        symbols.append(symbol)
    if len(symbols) != len(set(symbols)):
        raise ValueError("Huffman symbols must be unique")
    if len(weights) == 1:
        return {weights[0][0]: ""}
    counter = 0
    heap: list[tuple[int, int, tuple]] = []
    for symbol, weight in weights:
        heap.append((weight, counter, ("leaf", symbol)))
        counter += 1
    heapq.heapify(heap)
    while len(heap) > 1:
        left_w, _, left = heapq.heappop(heap)
        right_w, _, right = heapq.heappop(heap)
        heapq.heappush(heap, (left_w + right_w, counter, ("node", left, right)))
        counter += 1
    _weight, _stamp, root = heap[0]
    codes: dict[Hashable, str] = {}

    def walk(node: tuple, prefix: str) -> None:
        if node[0] == "leaf":
            codes[node[1]] = prefix
            return
        walk(node[1], prefix + "0")
        walk(node[2], prefix + "1")

    walk(root, "")
    return codes


class BinarySearchTree:
    """A finite binary search tree of totally ordered keys."""

    def __init__(self) -> None:
        self._root: tuple | None = None

    def insert(self, key: Hashable) -> None:
        def place(node: tuple | None) -> tuple:
            if node is None:
                return (key, None, None)
            node_key, left, right = node
            if key == node_key:
                return node
            if key < node_key:  # type: ignore[operator]
                return (node_key, place(left), right)
            return (node_key, left, place(right))

        self._root = place(self._root)

    def search(self, key: Hashable) -> bool:
        node = self._root
        while node is not None:
            node_key, left, right = node
            if key == node_key:
                return True
            node = left if key < node_key else right  # type: ignore[operator]
        return False

    def inorder(self) -> tuple[Hashable, ...]:
        keys: list[Hashable] = []

        def walk(node: tuple | None) -> None:
            if node is None:
                return
            walk(node[1])
            keys.append(node[0])
            walk(node[2])

        walk(self._root)
        return tuple(keys)


def spanning_tree(graph: object, root: Hashable) -> RootedTree:
    """Breadth-first spanning tree of a connected undirected graph."""
    if getattr(graph, "directed", False):
        raise ValueError("spanning tree is defined here for undirected graphs")
    nodes = getattr(graph, "nodes")
    neighbors = getattr(graph, "neighbors")
    if root not in nodes:
        raise ValueError("root is not in the graph")
    children: dict[Hashable, list[Hashable]] = {node: [] for node in nodes}
    seen = {root}
    queue: deque[Hashable] = deque([root])
    while queue:
        current = queue.popleft()
        for nxt in sorted(neighbors(current), key=repr):
            if nxt not in seen:
                seen.add(nxt)
                children[current].append(nxt)
                queue.append(nxt)
    if seen != set(nodes):
        raise ValueError("graph is disconnected")
    return RootedTree(children, root)
