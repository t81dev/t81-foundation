"""Finite graph algorithms: connectivity, paths, color, isomorphism, and planarity.

Hamilton paths, exact chromatic number, and isomorphism raise past an explicit node limit.
Planarity is the Demoucron–Malgrange–Pertuiset embedding test on each biconnected component.
"""

from __future__ import annotations

import heapq
from collections import deque
from typing import Hashable, Iterable

Node = Hashable
Edge = tuple[Node, Node]


def _nodes(graph: object) -> set[Node]:
    return set(getattr(graph, "nodes"))


def _neighbors(graph: object, node: Node) -> set[Node]:
    return set(getattr(graph, "neighbors")(node))


def _require_undirected(graph: object) -> None:
    if getattr(graph, "directed", False):
        raise ValueError("this operation is defined here for undirected graphs")


def is_tree(graph: object) -> bool:
    return bool(getattr(graph, "is_tree")())


def is_connected(graph: object) -> bool:
    _require_undirected(graph)
    nodes = _nodes(graph)
    if not nodes:
        return True
    start = next(iter(nodes))
    return getattr(graph, "reachable")(start) == getattr(graph, "nodes")


def is_strongly_connected(graph: object) -> bool:
    if not getattr(graph, "directed", False):
        raise ValueError("strong connectivity is defined here for directed graphs")
    nodes = getattr(graph, "nodes")
    if len(nodes) <= 1:
        return True
    reachable = getattr(graph, "reachable")
    return all(reachable(start) == nodes for start in nodes)


def is_regular(graph: object) -> bool:
    _require_undirected(graph)
    nodes = list(_nodes(graph))
    if not nodes:
        return True
    degree = len(_neighbors(graph, nodes[0]))
    return all(len(_neighbors(graph, node)) == degree for node in nodes[1:])


def is_complete(graph: object) -> bool:
    _require_undirected(graph)
    nodes = list(_nodes(graph))
    target = len(nodes) - 1
    return all(len(_neighbors(graph, node)) == target for node in nodes)


def is_cycle_graph(graph: object) -> bool:
    _require_undirected(graph)
    nodes = _nodes(graph)
    if len(nodes) < 3 or len(getattr(graph, "edges")) != len(nodes):
        return False
    return is_connected(graph) and all(len(_neighbors(graph, node)) == 2 for node in nodes)


def articulation_points(graph: object) -> frozenset[Node]:
    _require_undirected(graph)
    adj = {node: _neighbors(graph, node) for node in _nodes(graph)}
    disc: dict[Node, int] = {}
    low: dict[Node, int] = {}
    parent: dict[Node, Node | None] = {}
    points: set[Node] = set()
    time = 0

    def dfs(node: Node) -> None:
        nonlocal time
        time += 1
        disc[node] = low[node] = time
        children = 0
        for nxt in adj[node]:
            if nxt not in disc:
                parent[nxt] = node
                children += 1
                dfs(nxt)
                low[node] = min(low[node], low[nxt])
                if parent[node] is None and children > 1:
                    points.add(node)
                if parent[node] is not None and low[nxt] >= disc[node]:
                    points.add(node)
            elif nxt != parent.get(node):
                low[node] = min(low[node], disc[nxt])

    for node in adj:
        if node not in disc:
            parent[node] = None
            dfs(node)
    return frozenset(points)


def bridges(graph: object) -> frozenset[frozenset[Node]]:
    _require_undirected(graph)
    adj = {node: _neighbors(graph, node) for node in _nodes(graph)}
    disc: dict[Node, int] = {}
    low: dict[Node, int] = {}
    parent: dict[Node, Node | None] = {}
    found: set[frozenset[Node]] = set()
    time = 0

    def dfs(node: Node) -> None:
        nonlocal time
        time += 1
        disc[node] = low[node] = time
        for nxt in adj[node]:
            if nxt not in disc:
                parent[nxt] = node
                dfs(nxt)
                low[node] = min(low[node], low[nxt])
                if low[nxt] > disc[node]:
                    found.add(frozenset((node, nxt)))
            elif nxt != parent.get(node):
                low[node] = min(low[node], disc[nxt])

    for node in adj:
        if node not in disc:
            parent[node] = None
            dfs(node)
    return frozenset(found)


def shortest_path(graph: object, start: Node, goal: Node) -> tuple[Node, ...] | None:
    nodes = _nodes(graph)
    if start not in nodes or goal not in nodes:
        raise ValueError("endpoint is not in the graph")
    if start == goal:
        return (start,)
    parent: dict[Node, Node | None] = {start: None}
    queue: deque[Node] = deque([start])
    while queue:
        current = queue.popleft()
        for nxt in sorted(_neighbors(graph, current), key=repr):
            if nxt not in parent:
                parent[nxt] = current
                if nxt == goal:
                    path = [goal]
                    while parent[path[-1]] is not None:
                        path.append(parent[path[-1]])
                    path.reverse()
                    return tuple(path)
                queue.append(nxt)
    return None


def dijkstra(
    nodes: Iterable[Node],
    weighted_edges: Iterable[tuple[Node, Node, int]],
    start: Node,
    *,
    directed: bool = False,
) -> dict[Node, int]:
    """Non-negative shortest-path distances. Unreachable nodes are omitted."""
    node_set = set(nodes)
    if start not in node_set:
        raise ValueError("start is not in the node set")
    adj: dict[Node, list[tuple[Node, int]]] = {node: [] for node in node_set}
    for src, dst, weight in weighted_edges:
        if weight < 0:
            raise ValueError("Dijkstra requires non-negative weights")
        if src not in adj or dst not in adj:
            raise ValueError("edge endpoint is not in the node set")
        adj[src].append((dst, weight))
        if not directed:
            adj[dst].append((src, weight))
    distances = {start: 0}
    heap: list[tuple[int, int, Node]] = [(0, 0, start)]
    stamp = 0
    while heap:
        dist, _, node = heapq.heappop(heap)
        if dist != distances.get(node):
            continue
        for nxt, weight in adj[node]:
            candidate = dist + weight
            if nxt not in distances or candidate < distances[nxt]:
                distances[nxt] = candidate
                stamp += 1
                heapq.heappush(heap, (candidate, stamp, nxt))
    return distances


def kruskal(
    nodes: Iterable[Node], weighted_edges: Iterable[tuple[Node, Node, int]]
) -> tuple[tuple[Node, Node, int], ...]:
    """Minimum spanning tree of a connected undirected graph with non-negative weights."""
    node_list = list(dict.fromkeys(nodes))
    parent = {node: node for node in node_list}

    def find(node: Node) -> Node:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    chosen: list[tuple[Node, Node, int]] = []
    for src, dst, weight in sorted(weighted_edges, key=lambda edge: (edge[2], repr(edge[0]), repr(edge[1]))):
        if weight < 0:
            raise ValueError("Kruskal here requires non-negative weights")
        if src not in parent or dst not in parent:
            raise ValueError("edge endpoint is not in the node set")
        left, right = find(src), find(dst)
        if left != right:
            parent[left] = right
            chosen.append((src, dst, weight))
    if node_list and len(chosen) != len(node_list) - 1:
        raise ValueError("graph is disconnected")
    return tuple(chosen)


def prim(
    nodes: Iterable[Node], weighted_edges: Iterable[tuple[Node, Node, int]], start: Node
) -> tuple[tuple[Node, Node, int], ...]:
    """Minimum spanning tree grown from `start`."""
    node_list = list(dict.fromkeys(nodes))
    if node_list and start not in node_list:
        raise ValueError("start is not in the node set")
    adj: dict[Node, list[tuple[Node, int]]] = {node: [] for node in node_list}
    for src, dst, weight in weighted_edges:
        if weight < 0:
            raise ValueError("Prim here requires non-negative weights")
        if src not in adj or dst not in adj:
            raise ValueError("edge endpoint is not in the node set")
        adj[src].append((dst, weight))
        adj[dst].append((src, weight))
    if not node_list:
        return ()
    seen = {start}
    chosen: list[tuple[Node, Node, int]] = []
    while len(seen) < len(node_list):
        best: tuple[int, Node, Node] | None = None
        for node in seen:
            for nxt, weight in adj[node]:
                if nxt in seen:
                    continue
                if best is None or (weight, repr(node), repr(nxt)) < (best[0], repr(best[1]), repr(best[2])):
                    best = (weight, node, nxt)
        if best is None:
            raise ValueError("graph is disconnected")
        weight, src, dst = best
        seen.add(dst)
        chosen.append((src, dst, weight))
    return tuple(chosen)


def euler_circuit(graph: object) -> tuple[Node, ...] | None:
    """A closed trail through every edge, or None when none exists."""
    nodes = list(_nodes(graph))
    edges = list(getattr(graph, "edges"))
    if not edges:
        if not nodes:
            return ()
        return (sorted(nodes, key=repr)[0],)
    if getattr(graph, "directed", False):
        outgoing: dict[Node, list[Node]] = {node: [] for node in nodes}
        indegree = {node: 0 for node in nodes}
        for src, dst in edges:
            outgoing[src].append(dst)
            indegree[dst] += 1
        if any(len(outgoing[node]) != indegree[node] for node in nodes):
            return None
        for node in outgoing:
            outgoing[node].sort(key=repr)
        start = sorted((node for node in nodes if outgoing[node]), key=repr)[0]
        stack = [start]
        circuit: list[Node] = []
        while stack:
            current = stack[-1]
            if outgoing[current]:
                stack.append(outgoing[current].pop())
            else:
                circuit.append(stack.pop())
        circuit.reverse()
        if len(circuit) != len(edges) + 1:
            return None
        return tuple(circuit)
    adjacency: dict[Node, list[Node]] = {node: [] for node in nodes}
    for src, dst in edges:
        adjacency[src].append(dst)
        adjacency[dst].append(src)
    if any(len(adjacency[node]) % 2 for node in nodes):
        return None
    for node in adjacency:
        adjacency[node].sort(key=repr)
    start = sorted((node for node in nodes if adjacency[node]), key=repr)[0]
    stack = [start]
    circuit = []
    while stack:
        current = stack[-1]
        if adjacency[current]:
            nxt = adjacency[current].pop()
            adjacency[nxt].remove(current)
            stack.append(nxt)
        else:
            circuit.append(stack.pop())
    circuit.reverse()
    if len(circuit) != len(edges) + 1:
        return None
    return tuple(circuit)


def euler_trail(graph: object) -> tuple[Node, ...] | None:
    """An open or closed trail through every undirected edge, or None."""
    _require_undirected(graph)
    nodes = list(_nodes(graph))
    edges = list(getattr(graph, "edges"))
    adjacency: dict[Node, list[Node]] = {node: [] for node in nodes}
    for src, dst in edges:
        adjacency[src].append(dst)
        adjacency[dst].append(src)
    odds = [node for node in nodes if len(adjacency[node]) % 2]
    if len(odds) not in (0, 2):
        return None
    if not edges:
        return euler_circuit(graph)
    for node in adjacency:
        adjacency[node].sort(key=repr)
    start = sorted(odds, key=repr)[0] if odds else sorted((node for node in nodes if adjacency[node]), key=repr)[0]
    stack = [start]
    trail: list[Node] = []
    while stack:
        current = stack[-1]
        if adjacency[current]:
            nxt = adjacency[current].pop()
            adjacency[nxt].remove(current)
            stack.append(nxt)
        else:
            trail.append(stack.pop())
    trail.reverse()
    if len(trail) != len(edges) + 1:
        return None
    return tuple(trail)


def hamilton_path(graph: object, *, limit: int = 12) -> tuple[Node, ...] | None:
    nodes = sorted(_nodes(graph), key=repr)
    if len(nodes) > limit:
        raise ValueError(f"Hamilton search is limited to {limit} nodes")
    if not nodes:
        return ()
    adj = {node: _neighbors(graph, node) for node in nodes}

    def search(path: list[Node], seen: set[Node]) -> tuple[Node, ...] | None:
        if len(path) == len(nodes):
            return tuple(path)
        for nxt in sorted(adj[path[-1]], key=repr):
            if nxt in seen:
                continue
            seen.add(nxt)
            path.append(nxt)
            found = search(path, seen)
            if found is not None:
                return found
            path.pop()
            seen.remove(nxt)
        return None

    for start in nodes:
        found = search([start], {start})
        if found is not None:
            return found
    return None


def hamilton_cycle(graph: object, *, limit: int = 12) -> tuple[Node, ...] | None:
    path = hamilton_path(graph, limit=limit)
    if path is None or len(path) < 3:
        return None
    if path[0] in _neighbors(graph, path[-1]):
        return path + (path[0],)
    return None


def greedy_coloring(graph: object) -> dict[Node, int]:
    """Proper coloring. Nodes are considered in descending degree order."""
    _require_undirected(graph)
    nodes = sorted(_nodes(graph), key=lambda node: (-len(_neighbors(graph, node)), repr(node)))
    colors: dict[Node, int] = {}
    for node in nodes:
        used = {colors[nxt] for nxt in _neighbors(graph, node) if nxt in colors}
        color = 0
        while color in used:
            color += 1
        colors[node] = color
    return colors


def chromatic_number(graph: object, *, limit: int = 8) -> int:
    """Exact chromatic number. Raises past `limit` nodes."""
    _require_undirected(graph)
    nodes = sorted(_nodes(graph), key=lambda node: (-len(_neighbors(graph, node)), repr(node)))
    if len(nodes) > limit:
        raise ValueError(f"chromatic number is limited to {limit} nodes")
    if not nodes:
        return 0
    adj = {node: _neighbors(graph, node) for node in nodes}

    def colorable(colors_allowed: int) -> bool:
        assignment: dict[Node, int] = {}

        def paint(index: int) -> bool:
            if index == len(nodes):
                return True
            node = nodes[index]
            used = {assignment[nxt] for nxt in adj[node] if nxt in assignment}
            for color in range(colors_allowed):
                if color in used:
                    continue
                assignment[node] = color
                if paint(index + 1):
                    return True
                del assignment[node]
            return False

        return paint(0)

    for count in range(1, len(nodes) + 1):
        if colorable(count):
            return count
    return len(nodes)


def graphs_isomorphic(left: object, right: object, *, limit: int = 8) -> bool:
    """Exact isomorphism for directed or undirected simple graphs, up to `limit` nodes."""
    if getattr(left, "directed", False) != getattr(right, "directed", False):
        return False
    nodes_a = sorted(_nodes(left), key=repr)
    nodes_b = sorted(_nodes(right), key=repr)
    if len(nodes_a) > limit or len(nodes_b) > limit:
        raise ValueError(f"isomorphism check is limited to {limit} nodes")
    if len(nodes_a) != len(nodes_b) or len(getattr(left, "edges")) != len(getattr(right, "edges")):
        return False

    def signature(graph: object, node: Node) -> tuple[int, int]:
        outbound = len(_neighbors(graph, node))
        if getattr(graph, "directed", False):
            inbound = sum(1 for _src, dst in getattr(graph, "edges") if dst == node)
            return (inbound, outbound)
        return (outbound, outbound)

    domains = [
        [cand for cand in nodes_b if signature(right, cand) == signature(left, node)] for node in nodes_a
    ]
    out_a = {node: _neighbors(left, node) for node in nodes_a}
    out_b = {node: _neighbors(right, node) for node in nodes_b}
    used: set[Node] = set()
    assignment: dict[Node, Node] = {}

    def search(index: int) -> bool:
        if index == len(nodes_a):
            return True
        node = nodes_a[index]
        for cand in domains[index]:
            if cand in used:
                continue
            consistent = True
            for prev, image in assignment.items():
                if (prev in out_a[node]) != (image in out_b[cand]):
                    consistent = False
                    break
                if (node in out_a[prev]) != (cand in out_b[image]):
                    consistent = False
                    break
            if not consistent:
                continue
            used.add(cand)
            assignment[node] = cand
            if search(index + 1):
                return True
            del assignment[node]
            used.remove(cand)
        return False

    return search(0)


def _biconnected_edges(adj: dict[Node, set[Node]]) -> list[list[Edge]]:
    time = 0
    disc: dict[Node, int] = {}
    low: dict[Node, int] = {}
    parent: dict[Node, Node | None] = {}
    stack: list[Edge] = []
    components: list[list[Edge]] = []

    def dfs(node: Node) -> None:
        nonlocal time
        time += 1
        disc[node] = low[node] = time
        for nxt in sorted(adj[node], key=repr):
            if nxt not in disc:
                parent[nxt] = node
                stack.append((node, nxt))
                dfs(nxt)
                low[node] = min(low[node], low[nxt])
                if low[nxt] >= disc[node]:
                    component: list[Edge] = []
                    while stack:
                        edge = stack.pop()
                        component.append(edge)
                        if edge == (node, nxt):
                            break
                    components.append(component)
            elif nxt != parent.get(node) and disc[nxt] < disc[node]:
                stack.append((node, nxt))
                low[node] = min(low[node], disc[nxt])

    for node in sorted(adj, key=repr):
        if node not in disc:
            parent[node] = None
            dfs(node)
    return components


def _find_cycle(adj: dict[Node, set[Node]]) -> tuple[Node, ...] | None:
    color: dict[Node, int] = {}
    parent: dict[Node, Node | None] = {}
    for start in sorted(adj, key=repr):
        if start in color:
            continue
        stack = [(start, None, iter(sorted(adj[start], key=repr)))]
        parent[start] = None
        color[start] = 1
        while stack:
            node, previous, iterator = stack[-1]
            try:
                nxt = next(iterator)
            except StopIteration:
                color[node] = 2
                stack.pop()
                continue
            if nxt == previous:
                continue
            if nxt not in color:
                parent[nxt] = node
                color[nxt] = 1
                stack.append((nxt, node, iter(sorted(adj[nxt], key=repr))))
            elif color[nxt] == 1:
                cycle = [node]
                while cycle[-1] != nxt:
                    cycle.append(parent[cycle[-1]])
                cycle.reverse()
                return tuple(cycle)
    return None


def _split_face(
    face: tuple[Node, ...], start: Node, end: Node, internal: Sequence[Node]
) -> tuple[tuple[Node, ...], tuple[Node, ...]]:
    i = face.index(start)
    j = face.index(end)
    if i == j:
        raise ValueError("a path must meet a face in two vertices")
    middle = tuple(internal)
    if i > j:
        i, j = j, i
        middle = tuple(reversed(middle))
    left = (face[i],) + middle + face[j:] + face[:i]
    right = face[i : j + 1] + tuple(reversed(middle))
    return left, right


def _fragments(
    adj: dict[Node, set[Node]], embedded: set[Node], used: set[frozenset[Node]]
) -> list[dict[str, object]]:
    fragments: list[dict[str, object]] = []
    seen_chords: set[frozenset[Node]] = set()
    for src in embedded:
        for dst in adj[src]:
            edge = frozenset((src, dst))
            if dst in embedded and edge not in used and edge not in seen_chords:
                seen_chords.add(edge)
                fragments.append({"kind": "chord", "internal": set(), "contacts": (src, dst)})
    seen: set[Node] = set()
    for start in adj:
        if start in embedded or start in seen:
            continue
        stack = [start]
        seen.add(start)
        component = []
        while stack:
            node = stack.pop()
            component.append(node)
            for nxt in adj[node]:
                if nxt not in embedded and nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        contacts = []
        for node in component:
            for nxt in adj[node]:
                if nxt in embedded and nxt not in contacts:
                    contacts.append(nxt)
        fragments.append({"kind": "component", "internal": set(component), "contacts": tuple(contacts)})
    return fragments


def _fragment_path(
    adj: dict[Node, set[Node]],
    fragment: dict[str, object],
    start: Node,
    goal: Node,
    used: set[frozenset[Node]],
) -> tuple[Node, ...] | None:
    if fragment["kind"] == "chord":
        edge = frozenset((start, goal))
        if edge in used or goal not in adj[start]:
            return None
        return (start, goal)
    internal: set[Node] = fragment["internal"]  # type: ignore[assignment]
    parent: dict[Node, Node | None] = {start: None}
    queue: deque[Node] = deque([start])
    while queue:
        node = queue.popleft()
        candidates = adj[start] if node == start else adj[node]
        for nxt in candidates:
            edge = frozenset((node, nxt))
            if edge in used or nxt in parent:
                continue
            if nxt != goal and nxt not in internal:
                continue
            if node != start and node not in internal:
                continue
            parent[nxt] = node
            if nxt == goal:
                path = [goal]
                while path[-1] != start:
                    path.append(parent[path[-1]])
                path.reverse()
                return tuple(path)
            queue.append(nxt)
    return None


def _component_planar(adj: dict[Node, set[Node]]) -> list[tuple[Node, ...]] | None:
    """Face boundaries of a biconnected component, or None when it is nonplanar.

    An acyclic block returns an empty face list. A cyclic block returns one tuple per face.
    """
    nodes = list(adj)
    edge_count = sum(len(nbrs) for nbrs in adj.values()) // 2
    if len(nodes) >= 3 and edge_count > 3 * len(nodes) - 6:
        return None
    if len(nodes) <= 2:
        return []
    cycle = _find_cycle(adj)
    if cycle is None:
        return []
    used = {frozenset((cycle[index], cycle[(index + 1) % len(cycle)])) for index in range(len(cycle))}
    embedded = set(cycle)
    faces = [tuple(cycle), tuple(reversed(cycle))]
    guard = 0
    while True:
        guard += 1
        if guard > edge_count + 2:
            raise RuntimeError("planarity embedding did not finish")
        fragments = _fragments(adj, embedded, used)
        if not fragments:
            return faces
        ranked = []
        for fragment in fragments:
            contacts: tuple[Node, ...] = fragment["contacts"]  # type: ignore[assignment]
            if len(contacts) < 2:
                return None
            admissible = [
                index for index, face in enumerate(faces) if all(contact in face for contact in contacts)
            ]
            if not admissible:
                return None
            ranked.append((len(admissible), admissible, fragment))
        ranked.sort(key=lambda item: item[0])
        _count, admissible, fragment = ranked[0]
        placed = False
        contacts = fragment["contacts"]  # type: ignore[assignment]
        for face_index in admissible:
            face = faces[face_index]
            face_set = set(face)
            choices = [contact for contact in contacts if contact in face_set]
            for i, start in enumerate(choices):
                for goal in choices[i + 1 :]:
                    path = _fragment_path(adj, fragment, start, goal, used)
                    if path is None or len(path) < 2:
                        continue
                    internal = path[1:-1]
                    if any(node in embedded for node in internal):
                        continue
                    left, right = _split_face(face, path[0], path[-1], internal)
                    for src, dst in zip(path, path[1:]):
                        used.add(frozenset((src, dst)))
                    embedded.update(internal)
                    faces = faces[:face_index] + [left, right] + faces[face_index + 1 :]
                    placed = True
                    break
                if placed:
                    break
            if placed:
                break
        if not placed:
            return None


def graph_is_planar(graph: object) -> bool:
    """True when an undirected simple graph is planar."""
    _require_undirected(graph)
    adj = {node: _neighbors(graph, node) for node in _nodes(graph)}
    for component in _biconnected_edges(adj):
        comp_adj: dict[Node, set[Node]] = {}
        for src, dst in component:
            comp_adj.setdefault(src, set()).add(dst)
            comp_adj.setdefault(dst, set()).add(src)
        if _component_planar(comp_adj) is None:
            return False
    return True


def _undirected_components(adj: dict[Node, set[Node]]) -> list[list[Node]]:
    seen: set[Node] = set()
    components: list[list[Node]] = []
    for start in adj:
        if start in seen:
            continue
        stack = [start]
        seen.add(start)
        component: list[Node] = []
        while stack:
            node = stack.pop()
            component.append(node)
            for nxt in adj[node]:
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        components.append(component)
    return components


def euler_characteristic(graph: object) -> int:
    """v - e + f for a planar undirected graph, counting one shared outer face."""
    _require_undirected(graph)
    adj = {node: _neighbors(graph, node) for node in _nodes(graph)}
    if not adj:
        return 0
    components = _undirected_components(adj)
    node_component = {}
    for index, component in enumerate(components):
        for node in component:
            node_component[node] = index
    bounded = [0 for _ in components]
    for block in _biconnected_edges(adj):
        comp_adj: dict[Node, set[Node]] = {}
        for src, dst in block:
            comp_adj.setdefault(src, set()).add(dst)
            comp_adj.setdefault(dst, set()).add(src)
        faces = _component_planar(comp_adj)
        if faces is None:
            raise ValueError("Euler characteristic here requires a planar graph")
        if not faces:
            continue
        owner = node_component[next(iter(comp_adj))]
        bounded[owner] += len(faces) - 1
    faces = 1 + sum(bounded)
    vertices = len(adj)
    edges = sum(len(neighbors) for neighbors in adj.values()) // 2
    return vertices - edges + faces


def floyd_warshall(
    nodes: Iterable[Node],
    weighted_edges: Iterable[tuple[Node, Node, int]],
    *,
    directed: bool = False,
) -> dict[tuple[Node, Node], int]:
    """All-pairs distances. Missing pairs are unreachable. Rejects a negative cycle."""
    order = list(dict.fromkeys(nodes))
    index = {node: pos for pos, node in enumerate(order)}
    size = len(order)
    dist: list[list[int | None]] = [[None for _ in range(size)] for _ in range(size)]
    for pos in range(size):
        dist[pos][pos] = 0
    for src, dst, weight in weighted_edges:
        if src not in index or dst not in index:
            raise ValueError("edge endpoint is not in the node set")
        i, j = index[src], index[dst]
        if dist[i][j] is None or weight < dist[i][j]:
            dist[i][j] = weight
        if not directed and (dist[j][i] is None or weight < dist[j][i]):
            dist[j][i] = weight
    for mid in range(size):
        for src in range(size):
            for dst in range(size):
                left, right = dist[src][mid], dist[mid][dst]
                if left is None or right is None:
                    continue
                candidate = left + right
                if dist[src][dst] is None or candidate < dist[src][dst]:
                    dist[src][dst] = candidate
    for pos in range(size):
        if dist[pos][pos] is not None and dist[pos][pos] < 0:
            raise ValueError("negative cycle")
    return {
        (order[src], order[dst]): value
        for src in range(size)
        for dst in range(size)
        if (value := dist[src][dst]) is not None
    }


def bellman_ford(
    nodes: Iterable[Node],
    weighted_edges: Iterable[tuple[Node, Node, int]],
    start: Node,
    *,
    directed: bool = True,
) -> dict[Node, int]:
    """Single-source distances allowing negative weights. Raises on a reachable negative cycle."""
    order = list(dict.fromkeys(nodes))
    if start not in order:
        raise ValueError("start is not in the node set")
    edges: list[tuple[Node, Node, int]] = []
    node_set = set(order)
    for src, dst, weight in weighted_edges:
        if src not in node_set or dst not in node_set:
            raise ValueError("edge endpoint is not in the node set")
        edges.append((src, dst, weight))
        if not directed:
            edges.append((dst, src, weight))
    distances: dict[Node, int] = {start: 0}
    for _ in range(max(len(order) - 1, 0)):
        updated = False
        for src, dst, weight in edges:
            if src not in distances:
                continue
            candidate = distances[src] + weight
            if dst not in distances or candidate < distances[dst]:
                distances[dst] = candidate
                updated = True
        if not updated:
            break
    for src, dst, weight in edges:
        if src in distances and distances[src] + weight < distances.get(dst, distances[src] + weight + 1):
            raise ValueError("negative cycle")
    return distances
