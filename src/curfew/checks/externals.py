"""External / workspace dependency check.

Per member, over its THIRD_PARTY edges:

* **undeclared** (error): imported but not declared by this member and not declared
  by any sibling — likely a transitive of one of its own deps, or genuinely
  missing.
* **workspace leakage** (error): imported, not declared by this member, but
  declared by a *sibling* — it only resolves because of the shared workspace venv.
* **unused** (warning): declared (in the main dependencies) but never imported.
  Suppressed for distributions that provide no importable top-level (console-script
  -only tools, build backends) and for dev/optional groups unless ``unused_tools``.

UNKNOWN imports (not stdlib, not installed) surface as ``ext.unresolved`` warnings
(escalated to errors with ``strict_unresolved``).
"""

from __future__ import annotations

from collections.abc import Mapping

from curfew.classify.distributions import import_to_dists
from curfew.matching import matches_any
from curfew.model import (
    CheckResult,
    Config,
    EdgeClass,
    Graph,
    ImportRef,
    Member,
    Severity,
    Violation,
)


def check_externals(
    graph: Graph,
    config: Config,
    *,
    import_map: Mapping[str, tuple[str, ...]] | None = None,
    unused_tools: bool = False,
    strict_unresolved: bool = False,
) -> CheckResult:
    """Run the undeclared / unused / leakage / unresolved checks."""
    if import_map is None:
        import_map = import_to_dists()
    env_dists = {dist for dists in import_map.values() for dist in dists}

    members = {m.name: m for m in config.members}
    member_names = set(members)
    declared_all = {m.name: {d.dist for d in m.declared} for m in config.members}
    declared_by: dict[str, set[str]] = {}
    for name, dists in declared_all.items():
        for dist in dists:
            declared_by.setdefault(dist, set()).add(name)

    imported = _imported_third_party(graph)

    violations: list[Violation] = []
    for name, member in members.items():
        violations.extend(
            _member_imports(name, imported.get(name, {}), declared_all[name], declared_by, config)
        )
        violations.extend(
            _member_unused(
                member, imported.get(name, {}), member_names, env_dists, config, unused_tools
            )
        )

    violations.extend(_unresolved(graph, config, strict_unresolved))
    return CheckResult(violations=tuple(violations))


def _imported_third_party(graph: Graph) -> dict[str, dict[str, ImportRef]]:
    """member -> dist -> earliest import site (by file, line)."""
    imported: dict[str, dict[str, ImportRef]] = {}
    for edge in graph.edges:
        if edge.cls is not EdgeClass.THIRD_PARTY or edge.dist is None:
            continue
        node = graph.nodes.get(edge.src)
        owner = node.member if node is not None else None
        if owner is None:
            continue
        per_member = imported.setdefault(owner, {})
        current = per_member.get(edge.dist)
        if current is None or _ref_key(edge.ref) < _ref_key(current):
            per_member[edge.dist] = edge.ref
    return imported


def _member_imports(
    name: str,
    imports: dict[str, ImportRef],
    declared: set[str],
    declared_by: dict[str, set[str]],
    config: Config,
) -> list[Violation]:
    violations: list[Violation] = []
    for dist, ref in sorted(imports.items()):
        if dist in declared or dist in config.ignore_external:
            continue
        siblings = sorted(other for other in declared_by.get(dist, set()) if other != name)
        if siblings:
            violations.append(
                Violation(
                    code="ext.leak",
                    severity=Severity.ERROR,
                    message=(
                        f"{name} imports {dist} but does not declare it; it resolves only "
                        f"because sibling(s) {', '.join(siblings)} declare it"
                    ),
                    file=ref.file,
                    line=ref.lineno,
                    col=ref.col,
                    dst=dist,
                    member=name,
                    extra={"siblings": ",".join(siblings)},
                )
            )
        else:
            violations.append(
                Violation(
                    code="ext.undeclared",
                    severity=Severity.ERROR,
                    message=f"{name} imports {dist} but does not declare it as a dependency",
                    file=ref.file,
                    line=ref.lineno,
                    col=ref.col,
                    dst=dist,
                    member=name,
                )
            )
    return violations


def _member_unused(
    member: Member,
    imports: dict[str, ImportRef],
    member_names: set[str],
    env_dists: set[str],
    config: Config,
    unused_tools: bool,
) -> list[Violation]:
    candidates = {dep.dist for dep in member.declared if unused_tools or dep.source == "project"}
    pyproject = member.root / "pyproject.toml"
    violations: list[Violation] = []
    for dist in sorted(candidates):
        if dist in imports or dist in member_names or dist in config.ignore_unused:
            continue
        if dist not in env_dists:
            continue  # provides no importable top-level (console-script-only / not installed)
        violations.append(
            Violation(
                code="ext.unused",
                severity=Severity.WARNING,
                message=f"{member.name} declares {dist} but never imports it",
                file=pyproject,
                line=1,
                col=1,
                dst=dist,
                member=member.name,
            )
        )
    return violations


def _unresolved(graph: Graph, config: Config, strict: bool) -> list[Violation]:
    seen: set[tuple[str, str]] = set()
    severity = Severity.ERROR if strict else Severity.WARNING
    violations: list[Violation] = []
    for edge in graph.edges:
        if edge.cls is not EdgeClass.UNKNOWN:
            continue
        if matches_any(config.ignore_modules, edge.dst):
            continue
        node = graph.nodes.get(edge.src)
        owner = node.member if node is not None else ""
        top = edge.dst.split(".", 1)[0]
        key = (owner or "", top)
        if key in seen:
            continue
        seen.add(key)
        violations.append(
            Violation(
                code="ext.unresolved",
                severity=severity,
                message=(
                    f"{edge.src} imports {edge.dst}, which is not stdlib, first-party, "
                    "or an installed distribution"
                ),
                file=edge.ref.file,
                line=edge.ref.lineno,
                col=edge.ref.col,
                src=edge.src,
                dst=edge.dst,
                member=owner,
            )
        )
    return violations


def _ref_key(ref: ImportRef) -> tuple[str, int, int]:
    return (str(ref.file), ref.lineno, ref.col)
