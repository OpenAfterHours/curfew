from __future__ import annotations

from pathlib import Path

from curfew.discovery import discover
from curfew.graph import build_graph
from curfew.model import Edge


def _edge_classes(edges: tuple[Edge, ...]) -> set[tuple[str, str, str]]:
    return {(e.src, e.dst, e.cls.value) for e in edges}


def _dist_of(edges: tuple[Edge, ...], src: str, dst: str) -> str | None:
    return next(e.dist for e in edges if e.src == src and e.dst == dst)


def test_workspace_edge_classification(
    workspace: Path, import_map: dict[str, tuple[str, ...]]
) -> None:
    members = discover(workspace)
    result = build_graph(members, import_map=import_map)
    classes = _edge_classes(result.graph.edges)

    assert ("acme_core.engine", "acme_core.internal", "first_party_intra") in classes
    assert ("acme_core.engine", "requests", "third_party") in classes
    assert ("acme_core.internal", "json", "stdlib") in classes
    assert ("acme_web.app", "acme_core.engine", "first_party_cross") in classes
    assert ("acme_web.app", "requests", "third_party") in classes
    assert ("acme_web.app", "bs4", "third_party") in classes

    assert _dist_of(result.graph.edges, "acme_web.app", "bs4") == "beautifulsoup4"
    assert _dist_of(result.graph.edges, "acme_web.app", "requests") == "requests"


def test_single_pkg_relative_and_unknown(
    single_pkg: Path, import_map: dict[str, tuple[str, ...]]
) -> None:
    members = discover(single_pkg)
    result = build_graph(members, import_map=import_map)
    classes = _edge_classes(result.graph.edges)

    # `from solo import core`, `from . import core`, `from solo.core import compute`,
    # and `from ..core import compute` all resolve to solo.core.
    assert ("solo.io", "solo.core", "first_party_intra") in classes
    assert ("solo.cli", "solo.core", "first_party_intra") in classes
    assert ("solo.util.helpers", "solo.core", "first_party_intra") in classes

    assert ("solo.io", "yaml", "third_party") in classes
    assert ("solo.cli", "nonexistent_xyz", "unknown") in classes
    assert ("solo.core", "json", "stdlib") in classes


def test_beyond_top_level_diagnostic(
    single_pkg: Path, import_map: dict[str, tuple[str, ...]]
) -> None:
    members = discover(single_pkg)
    result = build_graph(members, import_map=import_map)

    escaping = [d for d in result.diagnostics if d.code == "import.beyond_top_level"]
    assert len(escaping) == 1
    assert escaping[0].src == "solo.util.helpers"

    # The escaping import produced no edge.
    assert not any(e.src == "solo.util.helpers" and "toofar" in e.dst for e in result.graph.edges)


def test_no_self_edges(workspace: Path, import_map: dict[str, tuple[str, ...]]) -> None:
    members = discover(workspace)
    result = build_graph(members, import_map=import_map)
    assert all(e.src != e.dst for e in result.graph.edges)


def test_ancestor_nodes_synthesized(
    single_pkg: Path, import_map: dict[str, tuple[str, ...]]
) -> None:
    members = discover(single_pkg)
    result = build_graph(members, import_map=import_map)
    # "solo" package node exists even though imports target submodules.
    assert "solo" in result.graph.nodes
    assert result.graph.nodes["solo"].member == "solo"
