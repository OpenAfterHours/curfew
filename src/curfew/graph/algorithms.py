"""Graph algorithms over the import graph — all iterative, no networkx.

Cycle detection (iterative Tarjan SCC), topological order (Kahn, cyclic nodes
appended last so a cycle never drops nodes), and reachability for dependents /
dependencies. Algorithms accept an adjacency mapping plus an optional node subset
so callers can restrict to, say, the first-party subgraph.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Mapping

from curfew.model import Graph, ModuleId

Adjacency = Mapping[ModuleId, frozenset[ModuleId]]


def strongly_connected_components(
    forward: Adjacency, nodes: Iterable[ModuleId] | None = None
) -> list[list[ModuleId]]:
    """Tarjan's SCC algorithm, iterative. Returns components in finish order."""
    order = list(forward) if nodes is None else list(nodes)
    node_set = set(order)

    index: dict[ModuleId, int] = {}
    low: dict[ModuleId, int] = {}
    on_stack: set[ModuleId] = set()
    stack: list[ModuleId] = []
    components: list[list[ModuleId]] = []
    counter = 0

    def neighbours(node: ModuleId) -> deque[ModuleId]:
        return deque(sorted(n for n in forward.get(node, ()) if n in node_set))

    for start in order:
        if start in index:
            continue
        work: list[tuple[ModuleId, deque[ModuleId]]] = [(start, neighbours(start))]
        index[start] = low[start] = counter
        counter += 1
        stack.append(start)
        on_stack.add(start)

        while work:
            node, pending = work[-1]
            descended = False
            while pending:
                nxt = pending.popleft()
                if nxt not in index:
                    index[nxt] = low[nxt] = counter
                    counter += 1
                    stack.append(nxt)
                    on_stack.add(nxt)
                    work.append((nxt, neighbours(nxt)))
                    descended = True
                    break
                if nxt in on_stack:
                    low[node] = min(low[node], index[nxt])
            if descended:
                continue

            if low[node] == index[node]:
                component: list[ModuleId] = []
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    component.append(member)
                    if member == node:
                        break
                components.append(component)

            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])

    return components


def find_cycles(
    forward: Adjacency, nodes: Iterable[ModuleId] | None = None
) -> list[list[ModuleId]]:
    """Return cycles: SCCs of size > 1, plus single nodes with a self-loop."""
    cycles: list[list[ModuleId]] = []
    for component in strongly_connected_components(forward, nodes):
        if len(component) > 1 or (
            len(component) == 1 and component[0] in forward.get(component[0], frozenset())
        ):
            cycles.append(component)
    return cycles


def topological_sort(forward: Adjacency, nodes: Iterable[ModuleId] | None = None) -> list[ModuleId]:
    """Kahn topological order. Nodes inside cycles are appended last, stably."""
    order = list(forward) if nodes is None else list(nodes)
    node_set = set(order)

    indegree: dict[ModuleId, int] = dict.fromkeys(order, 0)
    for node in order:
        for target in forward.get(node, ()):
            if target in node_set:
                indegree[target] += 1

    ready = deque(sorted(node for node in order if indegree[node] == 0))
    result: list[ModuleId] = []
    while ready:
        node = ready.popleft()
        result.append(node)
        for target in sorted(forward.get(node, ())):
            if target in node_set:
                indegree[target] -= 1
                if indegree[target] == 0:
                    ready.append(target)

    if len(result) < len(order):
        placed = set(result)
        result.extend(node for node in order if node not in placed)
    return result


def _reachable(adjacency: Adjacency, start: ModuleId) -> set[ModuleId]:
    seen: set[ModuleId] = set()
    queue = deque(adjacency.get(start, frozenset()))
    while queue:
        node = queue.popleft()
        if node in seen:
            continue
        seen.add(node)
        queue.extend(adjacency.get(node, frozenset()))
    seen.discard(start)
    return seen


def descendants(graph: Graph, start: ModuleId) -> set[ModuleId]:
    """All modules transitively imported by ``start``."""
    return _reachable(graph.forward, start)


def ancestors(graph: Graph, start: ModuleId) -> set[ModuleId]:
    """All modules that transitively import ``start``."""
    return _reachable(graph.reverse, start)


def direct_dependencies(graph: Graph, start: ModuleId) -> set[ModuleId]:
    """Modules directly imported by ``start``."""
    return set(graph.forward.get(start, frozenset()))


def direct_dependents(graph: Graph, start: ModuleId) -> set[ModuleId]:
    """Modules that directly import ``start``."""
    return set(graph.reverse.get(start, frozenset()))
