"""Render the import graph as GraphViz DOT text.

Offered for anyone who already has GraphViz; never required to run a check. This
only emits text — curfew never invokes the ``dot`` binary.
"""

from __future__ import annotations

from collections.abc import Sequence

from curfew.model import Graph, ModulePattern
from curfew.viz._view import build_view

_FILL = {
    "first_party": "#e8f0fe",
    "third_party": "#fef7e0",
    "stdlib": "#f1f3f4",
    "unknown": "#fce8e6",
}


def render_dot(
    graph: Graph,
    *,
    rankdir: str = "LR",
    first_party: bool = True,
    third_party: bool = False,
    stdlib: bool = False,
    unknown: bool = False,
    focus: Sequence[ModulePattern] = (),
) -> str:
    """Return a GraphViz ``digraph`` for the (filtered) import graph."""
    view = build_view(
        graph,
        first_party=first_party,
        third_party=third_party,
        stdlib=stdlib,
        unknown=unknown,
        focus=focus,
    )

    lines = [
        "digraph curfew {",
        f"    rankdir={rankdir};",
        '    node [shape=box, style="rounded,filled", fontname="sans-serif"];',
    ]
    for node in view.nodes:
        fill = _FILL.get(view.kind[node], "#ffffff")
        lines.append(f'    "{node}" [fillcolor="{fill}"];')
    for src, dst in view.edges:
        lines.append(f'    "{src}" -> "{dst}";')
    lines.append("}")
    return "\n".join(lines)
