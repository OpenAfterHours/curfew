"""Module boundary check over first-party edges.

A module that *has* a rule is default-deny: it may import only its declared
``depends_on`` targets plus its own subtree. A module with *no* rule is
unrestricted (incremental adoption) unless ``default_deny`` is set, in which case
only same-top-level-package imports are allowed. Importing a strict descendant of
a module that declares an enforced public interface is a bypass.
"""

from __future__ import annotations

from curfew.matching import matches_any, rule_for
from curfew.model import (
    CheckResult,
    Config,
    Edge,
    EdgeClass,
    Graph,
    ModuleRule,
    Severity,
    Violation,
)

_FIRST_PARTY = (EdgeClass.FIRST_PARTY_INTRA, EdgeClass.FIRST_PARTY_CROSS)


def check_boundaries(graph: Graph, config: Config) -> CheckResult:
    """Evaluate every first-party edge against the configured boundary rules."""
    violations: list[Violation] = []
    for edge in graph.edges:
        if edge.cls not in _FIRST_PARTY:
            continue
        violation = _check_edge(edge, config)
        if violation is not None:
            violations.append(violation)
    return CheckResult(violations=tuple(violations))


def _check_edge(edge: Edge, config: Config) -> Violation | None:
    src_rule = rule_for(config.rules, edge.src)
    allowed, deprecated = _is_allowed(edge, src_rule, config)

    if not allowed:
        code = "boundary.disallowed" if src_rule is not None else "boundary.no_rule"
        message = (
            f"{edge.src} cannot import {edge.dst}"
            if src_rule is not None
            else f"{edge.src} has no boundary rule (default_deny) and cannot import {edge.dst}"
        )
        return _violation(edge, code, Severity.ERROR, message)

    # The import is permitted; now check the target's public interface.
    dst_rule = rule_for(config.rules, edge.dst)
    if dst_rule is not None and dst_rule.interface_enforced and _bypasses_interface(edge, dst_rule):
        pkg = dst_rule.pattern.prefix
        allowed_names = ", ".join(dst_rule.interface) or "none"
        return _violation(
            edge,
            "boundary.interface_bypass",
            Severity.ERROR,
            f"{edge.src} bypasses the public interface of {pkg} (allowed: {allowed_names})",
        )

    if deprecated:
        return _violation(
            edge,
            "boundary.deprecated",
            Severity.WARNING,
            f"{edge.src} imports {edge.dst}, which is deprecated for it",
            extra={"kind": "deprecated"},
        )

    return None


def _is_allowed(edge: Edge, src_rule: ModuleRule | None, config: Config) -> tuple[bool, bool]:
    """Return ``(allowed, deprecated)`` for the edge under its source rule."""
    if src_rule is None:
        if not config.default_deny:
            return True, False
        # Strict mode: ungoverned modules may only import within their own package.
        same_package = edge.src.split(".", 1)[0] == edge.dst.split(".", 1)[0]
        return same_package, False

    if matches_any(src_rule.deprecated_on, edge.dst):
        return True, True
    if matches_any(src_rule.depends_on, edge.dst):
        return True, False
    if src_rule.pattern.matches(edge.dst):
        return True, False  # importing within the module's own subtree
    return False, False


def _bypasses_interface(edge: Edge, dst_rule: ModuleRule) -> bool:
    pkg = dst_rule.pattern.prefix
    interface = set(dst_rule.interface)

    if edge.dst == pkg:
        if not edge.ref.is_from:
            return False  # `import pkg` — attribute access is invisible to a static parse
        return any(name == "*" or name not in interface for name in edge.ref.names)

    if edge.dst.startswith(pkg + "."):
        submodule = edge.dst[len(pkg) + 1 :].split(".", 1)[0]
        return submodule not in interface

    return False


def _violation(
    edge: Edge,
    code: str,
    severity: Severity,
    message: str,
    *,
    extra: dict[str, str] | None = None,
) -> Violation:
    return Violation(
        code=code,
        severity=severity,
        message=message,
        file=edge.ref.file,
        line=edge.ref.lineno,
        col=edge.ref.col,
        src=edge.src,
        dst=edge.dst,
        member=None,
        extra=extra or {},
    )
