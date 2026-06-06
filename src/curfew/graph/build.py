"""Assemble the import graph from discovered members.

Two passes: first discover every first-party file and register its node (so we
know the full first-party module set), then parse each file and resolve + classify
its imports into edges. Resolving a ``from base import name`` to ``base.name``
requires the complete node set, which is why discovery must finish first.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from curfew.classify.classifier import ClassifierContext, classify_target
from curfew.classify.distributions import import_to_dists
from curfew.errors import DiscoveryError
from curfew.extraction.parser import parse_imports
from curfew.extraction.path_to_module import path_to_module
from curfew.extraction.relative import resolve_relative
from curfew.extraction.walker import iter_py_files
from curfew.model import Edge, Graph, ImportRef, Member, ModuleId, Node, Severity, Violation


@dataclass(frozen=True, slots=True)
class BuildResult:
    """The graph plus non-fatal diagnostics (parse errors, escaping relatives)."""

    graph: Graph
    diagnostics: tuple[Violation, ...] = ()


def build_graph(
    members: Sequence[Member],
    *,
    known_first_party: Sequence[str] = (),
    import_map: Mapping[str, tuple[str, ...]] | None = None,
) -> BuildResult:
    """Build the import :class:`Graph` for the given members."""
    if import_map is None:
        import_map = import_to_dists()

    first_party, file_owner = _discover_nodes(members)
    _synthesize_ancestors(first_party)

    ctx = ClassifierContext(
        first_party=first_party,
        top_level_owner=_top_level_owner(members),
        declared_by_member={m.name: frozenset(d.dist for d in m.declared) for m in members},
        known_first_party=frozenset(known_first_party),
        import_map=import_map,
    )

    edges: list[Edge] = []
    diagnostics: list[Violation] = []
    for file, (module, owner) in sorted(file_owner.items()):
        is_package = first_party[module].is_package
        refs, diag = parse_imports(file)
        if diag is not None:
            diagnostics.append(diag)
        for ref in refs:
            targets, escaped = _resolve_targets(ref, module, is_package, first_party)
            if escaped:
                diagnostics.append(_escaping_diag(ref, module))
                continue
            for dst in targets:
                if dst == module:
                    continue  # drop self-edges (e.g. `from . import CONST` in __init__)
                edge_class, dist = classify_target(ctx, dst, owner)
                edges.append(Edge(src=module, dst=dst, cls=edge_class, ref=ref, dist=dist))

    graph = _assemble(first_party, edges)
    return BuildResult(graph=graph, diagnostics=tuple(diagnostics))


def _discover_nodes(
    members: Sequence[Member],
) -> tuple[dict[ModuleId, Node], dict[Path, tuple[ModuleId, str]]]:
    first_party: dict[ModuleId, Node] = {}
    file_owner: dict[Path, tuple[ModuleId, str]] = {}
    for member in members:
        for file in iter_py_files(member.source_roots):
            module = path_to_module(file, member.source_roots)
            if module is None:
                continue
            resolved = file.resolve()
            existing = first_party.get(module)
            if existing is not None and existing.file != resolved:
                raise DiscoveryError(
                    f"module {module!r} maps to two files: {existing.file} and {resolved}"
                )
            first_party[module] = Node(
                id=module,
                file=resolved,
                member=member.name,
                is_package=(file.name == "__init__.py"),
            )
            file_owner[resolved] = (module, member.name)
    return first_party, file_owner


def _synthesize_ancestors(first_party: dict[ModuleId, Node]) -> None:
    """Ensure intermediate package nodes exist (e.g. ``a`` and ``a.b`` for ``a.b.c``)."""
    for module in list(first_party):
        member = first_party[module].member
        parts = module.split(".")
        for index in range(1, len(parts)):
            ancestor = ".".join(parts[:index])
            if ancestor not in first_party:
                first_party[ancestor] = Node(id=ancestor, file=None, member=member, is_package=True)


def _top_level_owner(members: Sequence[Member]) -> dict[str, str]:
    owner: dict[str, str] = {}
    for member in members:
        for top in member.top_level_modules:
            owner[top] = member.name
    return owner


def _resolve_targets(
    ref: ImportRef, current: ModuleId, is_package: bool, first_party: Mapping[ModuleId, Node]
) -> tuple[list[ModuleId], bool]:
    """Resolve one import to its target module ids. Returns ``(targets, escaped)``."""
    if not ref.is_from:
        return ([ref.names[0]] if ref.names else []), False

    if ref.level > 0:
        base = resolve_relative(current, is_package, ref.level, ref.module)
        if base is None:
            return [], True  # beyond top-level
    else:
        base = ref.module
        if base is None:
            return [], False

    targets: list[ModuleId] = []
    for name in ref.names:
        if name == "*":
            targets.append(base)
            continue
        candidate = f"{base}.{name}"
        targets.append(candidate if candidate in first_party else base)

    # De-duplicate, preserving first-seen order.
    seen: set[ModuleId] = set()
    ordered: list[ModuleId] = []
    for target in targets:
        if target not in seen:
            seen.add(target)
            ordered.append(target)
    return ordered, False


def _assemble(first_party: dict[ModuleId, Node], edges: list[Edge]) -> Graph:
    nodes: dict[ModuleId, Node] = dict(first_party)
    for edge in edges:
        if edge.dst not in nodes:
            nodes[edge.dst] = Node(id=edge.dst, file=None, member=None, is_package=False)

    forward: dict[ModuleId, set[ModuleId]] = {node: set() for node in nodes}
    reverse: dict[ModuleId, set[ModuleId]] = {node: set() for node in nodes}
    for edge in edges:
        forward[edge.src].add(edge.dst)
        reverse[edge.dst].add(edge.src)

    return Graph(
        nodes=nodes,
        edges=tuple(edges),
        forward={node: frozenset(dsts) for node, dsts in forward.items()},
        reverse={node: frozenset(srcs) for node, srcs in reverse.items()},
    )


def _escaping_diag(ref: ImportRef, module: ModuleId) -> Violation:
    return Violation(
        code="import.beyond_top_level",
        severity=Severity.WARNING,
        message=f"relative import {ref.raw!r} escapes the top-level package",
        file=ref.file,
        line=ref.lineno,
        col=ref.col,
        src=module,
    )
