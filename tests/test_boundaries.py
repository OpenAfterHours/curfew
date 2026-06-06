from __future__ import annotations

from pathlib import Path

from curfew.checks.boundaries import check_boundaries
from curfew.config import load_config
from curfew.graph import build_graph
from curfew.matching import compile_pattern
from curfew.model import (
    Config,
    Edge,
    EdgeClass,
    Graph,
    ImportRef,
    ModuleRule,
    Severity,
)


def _edge(
    src: str,
    dst: str,
    *,
    cls: EdgeClass = EdgeClass.FIRST_PARTY_CROSS,
    is_from: bool = True,
    names: tuple[str, ...] = ("x",),
) -> Edge:
    ref = ImportRef(
        raw=dst,
        is_from=is_from,
        level=0,
        module=dst,
        names=names,
        lineno=1,
        col=1,
        file=Path("f.py"),
    )
    return Edge(src=src, dst=dst, cls=cls, ref=ref)


def _graph(*edges: Edge) -> Graph:
    return Graph(nodes={}, edges=tuple(edges), forward={}, reverse={})


def _config(*rules: ModuleRule, default_deny: bool = False) -> Config:
    return Config(root=Path(), rules=tuple(rules), default_deny=default_deny)


def test_workspace_has_exactly_one_boundary_violation(
    workspace: Path, import_map: dict[str, tuple[str, ...]]
) -> None:
    config = load_config(workspace)
    result = build_graph(config.members, import_map=import_map)
    check = check_boundaries(result.graph, config)

    assert len(check.violations) == 1
    violation = check.violations[0]
    assert violation.code == "boundary.disallowed"
    assert violation.severity is Severity.ERROR
    assert violation.src == "acme_core.engine"
    assert violation.dst == "acme_core.internal"
    assert violation.file.name == "engine.py"


def test_depends_on_and_own_subtree_allowed() -> None:
    rule = ModuleRule(
        pattern=compile_pattern("pkg.io"),
        depends_on=(compile_pattern("pkg.core"),),
    )
    config = _config(rule)
    graph = _graph(
        _edge("pkg.io", "pkg.core.readers"),  # depends_on subtree -> ok
        _edge("pkg.io", "pkg.io.helpers"),  # own subtree -> ok
        _edge("pkg.io", "pkg.secret"),  # not allowed -> error
    )
    result = check_boundaries(graph, config)
    assert [v.dst for v in result.violations] == ["pkg.secret"]
    assert result.violations[0].code == "boundary.disallowed"


def test_deprecated_is_a_warning() -> None:
    rule = ModuleRule(
        pattern=compile_pattern("pkg.io"),
        depends_on=(compile_pattern("pkg.core"),),
        deprecated_on=(compile_pattern("pkg.legacy"),),
    )
    result = check_boundaries(_graph(_edge("pkg.io", "pkg.legacy.db")), _config(rule))
    assert len(result.violations) == 1
    assert result.violations[0].code == "boundary.deprecated"
    assert result.violations[0].severity is Severity.WARNING


def test_interface_bypass_on_descendant() -> None:
    core = ModuleRule(
        pattern=compile_pattern("pkg.core"),
        interface=("api",),
        interface_enforced=True,
    )
    graph = _graph(
        _edge("pkg.app", "pkg.core.api"),  # public submodule -> ok
        _edge("pkg.app", "pkg.core.internal"),  # bypass -> error
    )
    result = check_boundaries(graph, _config(core))
    assert [v.dst for v in result.violations] == ["pkg.core.internal"]
    assert result.violations[0].code == "boundary.interface_bypass"


def test_interface_bypass_on_from_import_name() -> None:
    core = ModuleRule(
        pattern=compile_pattern("pkg.core"),
        interface=("api",),
        interface_enforced=True,
    )
    graph = _graph(
        _edge("pkg.app", "pkg.core", is_from=True, names=("api",)),  # public -> ok
        _edge("pkg.app", "pkg.core", is_from=True, names=("helper",)),  # private name -> bypass
    )
    result = check_boundaries(graph, _config(core))
    assert len(result.violations) == 1
    assert result.violations[0].code == "boundary.interface_bypass"


def test_default_deny_flags_cross_package_for_ungoverned() -> None:
    config = _config(default_deny=True)
    graph = _graph(
        _edge("a.x", "a.y"),  # same top-level package -> ok
        _edge("a.x", "b.y"),  # cross package, no rule -> error
    )
    result = check_boundaries(graph, config)
    assert [v.dst for v in result.violations] == ["b.y"]
    assert result.violations[0].code == "boundary.no_rule"


def test_incremental_allows_ungoverned_by_default() -> None:
    result = check_boundaries(_graph(_edge("a.x", "b.y")), _config())
    assert result.violations == ()
