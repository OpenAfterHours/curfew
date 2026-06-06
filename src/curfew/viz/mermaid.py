"""Render the import graph as a Mermaid flowchart.

Mermaid renders client-side in GitHub and MkDocs/Zensical with nothing installed,
so the graph data stays entirely local. This is curfew's default visual output.
"""

from __future__ import annotations

from collections.abc import Sequence

from curfew.model import Graph, ModulePattern
from curfew.viz._view import build_view

_CLASS_DEFS = {
    "first_party": "fill:#e8f0fe,stroke:#1a73e8,color:#202124",
    "third_party": "fill:#fef7e0,stroke:#f29900,color:#202124",
    "stdlib": "fill:#f1f3f4,stroke:#9aa0a6,color:#202124",
    "unknown": "fill:#fce8e6,stroke:#d93025,color:#202124",
}


def render_mermaid(
    graph: Graph,
    *,
    direction: str = "LR",
    first_party: bool = True,
    third_party: bool = False,
    stdlib: bool = False,
    unknown: bool = False,
    focus: Sequence[ModulePattern] = (),
) -> str:
    """Return a Mermaid ``flowchart`` for the (filtered) import graph."""
    view = build_view(
        graph,
        first_party=first_party,
        third_party=third_party,
        stdlib=stdlib,
        unknown=unknown,
        focus=focus,
    )

    ids = {node: f"n{index}" for index, node in enumerate(view.nodes)}
    lines = [f"flowchart {direction}"]

    for node in view.nodes:
        lines.append(f'    {ids[node]}["{node}"]')

    for src, dst in view.edges:
        lines.append(f"    {ids[src]} --> {ids[dst]}")

    # Styling: one classDef per kind, then assign nodes to their kind's class.
    by_kind: dict[str, list[str]] = {}
    for node in view.nodes:
        by_kind.setdefault(view.kind[node], []).append(ids[node])
    for kind, definition in _CLASS_DEFS.items():
        if kind in by_kind:
            lines.append(f"    classDef {kind} {definition}")
    for kind, node_ids in sorted(by_kind.items()):
        if kind in _CLASS_DEFS:
            lines.append(f"    class {','.join(node_ids)} {kind}")

    return "\n".join(lines)
