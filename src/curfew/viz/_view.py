"""Select and categorise the nodes/edges a renderer should draw.

A :class:`GraphView` is the renderer-agnostic, filtered, deterministic projection
of the import graph: which nodes to draw, which edges connect them, and each
node's kind (for styling). Both the Mermaid and DOT renderers build on this so
their filtering and ordering stay identical.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from curfew.model import EdgeClass, Graph, ModuleId, ModulePattern

_CLASS_KIND = {
    EdgeClass.THIRD_PARTY: "third_party",
    EdgeClass.STDLIB: "stdlib",
    EdgeClass.UNKNOWN: "unknown",
    EdgeClass.FIRST_PARTY_INTRA: "first_party",
    EdgeClass.FIRST_PARTY_CROSS: "first_party",
}


@dataclass(frozen=True, slots=True)
class GraphView:
    nodes: tuple[ModuleId, ...]
    edges: tuple[tuple[ModuleId, ModuleId], ...]
    kind: dict[ModuleId, str]


def build_view(
    graph: Graph,
    *,
    first_party: bool = True,
    third_party: bool = False,
    stdlib: bool = False,
    unknown: bool = False,
    focus: Sequence[ModulePattern] = (),
) -> GraphView:
    """Project the graph to the nodes/edges/kinds the renderers should draw."""
    kind = _node_kinds(graph)
    wanted = {
        "first_party": first_party,
        "third_party": third_party,
        "stdlib": stdlib,
        "unknown": unknown,
    }

    def included(node: ModuleId) -> bool:
        if not wanted.get(kind.get(node, "unknown"), False):
            return False
        return not focus or any(pattern.matches(node) for pattern in focus)

    nodes = tuple(sorted(node for node in graph.nodes if included(node)))
    node_set = set(nodes)
    edges = tuple(
        sorted(
            {
                (edge.src, edge.dst)
                for edge in graph.edges
                if edge.src in node_set and edge.dst in node_set
            }
        )
    )
    return GraphView(nodes=nodes, edges=edges, kind={n: kind[n] for n in nodes})


def _node_kinds(graph: Graph) -> dict[ModuleId, str]:
    kind: dict[ModuleId, str] = {}
    for node_id, node in graph.nodes.items():
        if node.member is not None:
            kind[node_id] = "first_party"
    for edge in graph.edges:
        if edge.dst not in kind:
            kind[edge.dst] = _CLASS_KIND.get(edge.cls, "unknown")
    return kind
