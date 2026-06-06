from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from curfew.checks.externals import check_externals
from curfew.checks.runner import run_checks
from curfew.config import load_config
from curfew.graph import build_graph
from curfew.model import (
    Config,
    DepSpec,
    Edge,
    EdgeClass,
    Graph,
    ImportRef,
    Member,
    ModulePattern,
    Node,
    Severity,
)


def _member(name: str, deps: Sequence[tuple[str, str]]) -> Member:
    return Member(
        name=name,
        root=Path(name),
        source_roots=(),
        declared=tuple(
            DepSpec(raw=dist, dist=dist, extras=frozenset(), source=source) for dist, source in deps
        ),
        top_level_modules=frozenset(),
    )


def _edge(src: str, dst: str, *, cls: EdgeClass, dist: str | None = None) -> Edge:
    ref = ImportRef(
        raw=dst,
        is_from=False,
        level=0,
        module=None,
        names=(dst,),
        lineno=7,
        col=1,
        file=Path(f"{src.replace('.', '/')}.py"),
    )
    return Edge(src=src, dst=dst, cls=cls, ref=ref, dist=dist)


def _graph(nodes: Sequence[Node], edges: Sequence[Edge]) -> Graph:
    return Graph(nodes={n.id: n for n in nodes}, edges=tuple(edges), forward={}, reverse={})


def _config(
    members: Sequence[Member],
    *,
    default_deny: bool = False,
    ignore_external: frozenset[str] = frozenset(),
    ignore_unused: frozenset[str] = frozenset(),
    ignore_modules: tuple[ModulePattern, ...] = (),
) -> Config:
    return Config(
        root=Path(),
        members=tuple(members),
        default_deny=default_deny,
        ignore_external=ignore_external,
        ignore_unused=ignore_unused,
        ignore_modules=ignore_modules,
    )


def test_undeclared_when_nobody_declares() -> None:
    members = [_member("app", [])]
    graph = _graph(
        [Node("app.main", None, "app", False)],
        [_edge("app.main", "requests", cls=EdgeClass.THIRD_PARTY, dist="requests")],
    )
    result = check_externals(graph, _config(members), import_map={"requests": ("requests",)})
    codes = [v.code for v in result.violations]
    assert codes == ["ext.undeclared"]
    assert result.violations[0].dst == "requests"


def test_leak_when_sibling_declares() -> None:
    members = [_member("core", [("requests", "project")]), _member("web", [])]
    graph = _graph(
        [Node("core.svc", None, "core", False), Node("web.app", None, "web", False)],
        [
            # core declares and uses requests (so it is not flagged unused)...
            _edge("core.svc", "requests", cls=EdgeClass.THIRD_PARTY, dist="requests"),
            # ...while web imports it without declaring it -> leak via the sibling.
            _edge("web.app", "requests", cls=EdgeClass.THIRD_PARTY, dist="requests"),
        ],
    )
    result = check_externals(graph, _config(members), import_map={"requests": ("requests",)})
    assert [v.code for v in result.violations] == ["ext.leak"]
    assert result.violations[0].member == "web"
    assert result.violations[0].extra["siblings"] == "core"


def test_unused_main_dependency() -> None:
    members = [_member("app", [("click", "project")])]
    graph = _graph([Node("app.main", None, "app", False)], [])
    result = check_externals(graph, _config(members), import_map={"click": ("click",)})
    assert [v.code for v in result.violations] == ["ext.unused"]
    assert result.violations[0].severity is Severity.WARNING


def test_unused_suppressed_for_non_importable_dist() -> None:
    # ruff provides no importable top-level: it never appears in the import map.
    members = [_member("app", [("ruff", "project")])]
    result = check_externals(_graph([], []), _config(members), import_map={"click": ("click",)})
    assert result.violations == ()


def test_unused_excludes_workspace_member() -> None:
    members = [_member("core", []), _member("web", [("core", "project")])]
    result = check_externals(_graph([], []), _config(members), import_map={"core": ("core",)})
    assert result.violations == ()


def test_ignore_external_suppresses_undeclared() -> None:
    members = [_member("app", [])]
    graph = _graph(
        [Node("app.main", None, "app", False)],
        [_edge("app.main", "setuptools", cls=EdgeClass.THIRD_PARTY, dist="setuptools")],
    )
    config = _config(members, ignore_external=frozenset({"setuptools"}))
    result = check_externals(graph, config, import_map={"setuptools": ("setuptools",)})
    assert result.violations == ()


def test_dev_group_unused_only_with_unused_tools() -> None:
    members = [_member("app", [("pytest", "group:dev")])]
    graph = _graph([], [])
    import_map = {"pytest": ("pytest",)}

    default = check_externals(graph, _config(members), import_map=import_map)
    assert default.violations == ()  # dev group excluded by default

    opted_in = check_externals(graph, _config(members), import_map=import_map, unused_tools=True)
    assert [v.code for v in opted_in.violations] == ["ext.unused"]


def test_unresolved_warning_and_strict() -> None:
    members = [_member("app", [])]
    graph = _graph(
        [Node("app.main", None, "app", False)],
        [_edge("app.main", "mystery", cls=EdgeClass.UNKNOWN)],
    )
    warn = check_externals(graph, _config(members), import_map={})
    assert [(v.code, v.severity) for v in warn.violations] == [("ext.unresolved", Severity.WARNING)]

    strict = check_externals(graph, _config(members), import_map={}, strict_unresolved=True)
    assert strict.violations[0].severity is Severity.ERROR


def test_workspace_has_exactly_three_external_violations(
    workspace: Path, import_map: dict[str, tuple[str, ...]]
) -> None:
    config = load_config(workspace)
    result = build_graph(config.members, import_map=import_map)
    check = check_externals(result.graph, config, import_map=import_map)

    by_code = {(v.code, v.dst, v.member) for v in check.violations}
    assert by_code == {
        ("ext.unused", "click", "acme-core"),
        ("ext.undeclared", "beautifulsoup4", "acme-web"),
        ("ext.leak", "requests", "acme-web"),
    }


def test_run_checks_finds_all_four_planted_violations(
    workspace: Path, import_map: dict[str, tuple[str, ...]]
) -> None:
    config = load_config(workspace)
    built = build_graph(config.members, import_map=import_map)
    result = run_checks(
        built.graph,
        config,
        build_diagnostics=built.diagnostics,
        import_map=import_map,
    )
    codes = sorted(v.code for v in result.violations)
    assert codes == ["boundary.disallowed", "ext.leak", "ext.undeclared", "ext.unused"]
    assert not result.ok  # there are errors -> CI gate fails
