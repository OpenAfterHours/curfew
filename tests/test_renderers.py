from __future__ import annotations

from pathlib import Path

from curfew.discovery import discover
from curfew.graph import build_graph
from curfew.matching import compile_pattern
from curfew.viz.dot import render_dot
from curfew.viz.mermaid import render_mermaid


def _graph(workspace: Path, import_map: dict[str, tuple[str, ...]]):
    return build_graph(discover(workspace), import_map=import_map).graph


def test_mermaid_first_party_only(workspace: Path, import_map: dict[str, tuple[str, ...]]) -> None:
    out = render_mermaid(_graph(workspace, import_map))
    assert out.startswith("flowchart LR")
    assert '"acme_core.engine"' in out
    assert '"acme_core.internal"' in out
    # third-party excluded by default
    assert "requests" not in out
    assert "beautifulsoup4" not in out
    # the first-party edge is drawn
    assert " --> " in out
    assert "classDef first_party" in out


def test_mermaid_includes_third_party_when_asked(
    workspace: Path, import_map: dict[str, tuple[str, ...]]
) -> None:
    out = render_mermaid(_graph(workspace, import_map), third_party=True)
    assert '"requests"' in out
    assert "classDef third_party" in out


def test_mermaid_is_deterministic(workspace: Path, import_map: dict[str, tuple[str, ...]]) -> None:
    graph = _graph(workspace, import_map)
    assert render_mermaid(graph) == render_mermaid(graph)


def test_dot_structure(workspace: Path, import_map: dict[str, tuple[str, ...]]) -> None:
    out = render_dot(_graph(workspace, import_map))
    assert out.startswith("digraph curfew {")
    assert out.strip().endswith("}")
    assert "rankdir=LR;" in out
    assert '"acme_core.engine" -> "acme_core.internal";' in out


def test_focus_filters_nodes(workspace: Path, import_map: dict[str, tuple[str, ...]]) -> None:
    graph = _graph(workspace, import_map)
    out = render_mermaid(graph, focus=(compile_pattern("acme_web"),))
    assert '"acme_web.app"' in out
    assert '"acme_core.internal"' not in out  # filtered out
