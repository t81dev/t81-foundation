"""Rooted trees, traversals, expression trees, and spanning trees."""

from __future__ import annotations

from collections import deque
from typing import Hashable, Mapping, Sequence, TypeVar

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
