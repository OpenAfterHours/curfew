from __future__ import annotations

from curfew.graph.algorithms import (
    find_cycles,
    strongly_connected_components,
    topological_sort,
)


def _adj(mapping: dict[str, set[str]]) -> dict[str, frozenset[str]]:
    return {k: frozenset(v) for k, v in mapping.items()}


def test_no_cycles_in_dag() -> None:
    forward = _adj({"a": {"b", "c"}, "b": {"c"}, "c": set()})
    assert find_cycles(forward) == []


def test_detects_simple_cycle() -> None:
    forward = _adj({"a": {"b"}, "b": {"c"}, "c": {"a"}})
    cycles = find_cycles(forward)
    assert len(cycles) == 1
    assert set(cycles[0]) == {"a", "b", "c"}


def test_detects_self_loop() -> None:
    forward = _adj({"a": {"a"}})
    cycles = find_cycles(forward)
    assert cycles == [["a"]]


def test_two_independent_cycles() -> None:
    forward = _adj({"a": {"b"}, "b": {"a"}, "x": {"y"}, "y": {"x"}, "z": set()})
    cycles = find_cycles(forward)
    assert len(cycles) == 2


def test_topological_sort_respects_order() -> None:
    forward = _adj({"a": {"b"}, "b": {"c"}, "c": set()})
    order = topological_sort(forward)
    assert order.index("a") < order.index("b") < order.index("c")


def test_topological_sort_keeps_cyclic_nodes() -> None:
    forward = _adj({"a": {"b"}, "b": {"a"}, "c": {"a"}})
    order = topological_sort(forward)
    # Cycle does not drop nodes: every node is present.
    assert set(order) == {"a", "b", "c"}


def test_scc_count() -> None:
    forward = _adj({"a": {"b"}, "b": {"a"}, "c": {"b"}})
    sccs = strongly_connected_components(forward)
    sizes = sorted(len(c) for c in sccs)
    assert sizes == [1, 2]
