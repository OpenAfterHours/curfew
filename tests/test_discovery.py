from __future__ import annotations

from pathlib import Path

from curfew.discovery import discover


def test_single_package(single_pkg: Path) -> None:
    members = discover(single_pkg)
    assert len(members) == 1
    member = members[0]
    assert member.name == "solo"
    assert member.source_roots[0].name == "src"
    assert member.top_level_modules == frozenset({"solo"})
    assert {d.dist for d in member.declared} == {"pyyaml"}


def test_workspace_members(workspace: Path) -> None:
    members = discover(workspace)
    names = {m.name for m in members}
    assert names == {"acme-core", "acme-web"}

    by_name = {m.name: m for m in members}
    assert {d.dist for d in by_name["acme-core"].declared} == {"requests", "click"}
    assert {d.dist for d in by_name["acme-web"].declared} == {"acme-core"}
    assert by_name["acme-core"].top_level_modules == frozenset({"acme_core"})
    assert by_name["acme-web"].top_level_modules == frozenset({"acme_web"})


def test_dependency_sources_recorded(workspace: Path) -> None:
    members = discover(workspace)
    core = next(m for m in members if m.name == "acme-core")
    assert all(d.source == "project" for d in core.declared)
