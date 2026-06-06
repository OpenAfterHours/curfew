"""Module pattern compilation and longest-prefix rule selection.

Shared by config parsing and the boundary check so both use identical matching
semantics. A pattern matches a module by prefix; a trailing ``!`` makes it exact,
a trailing ``.*`` is explicit subtree sugar (the default is already subtree).
"""

from __future__ import annotations

from collections.abc import Iterable

from curfew.model import ModuleId, ModulePattern, ModuleRule


def compile_pattern(spec: str) -> ModulePattern:
    """Compile a config string into a :class:`ModulePattern`."""
    spec = spec.strip()
    if spec.endswith("!"):
        return ModulePattern(prefix=spec[:-1], exact_only=True)
    if spec.endswith(".*"):
        return ModulePattern(prefix=spec[:-2], exact_only=False)
    return ModulePattern(prefix=spec, exact_only=False)


def _specificity(pattern: ModulePattern) -> tuple[int, int]:
    # Longer prefixes win; on a tie, an exact pattern beats a subtree pattern.
    return (len(pattern.prefix), 1 if pattern.exact_only else 0)


def matches_any(patterns: Iterable[ModulePattern], module: ModuleId) -> bool:
    """True if any pattern matches the module."""
    return any(pattern.matches(module) for pattern in patterns)


def rule_for(rules: Iterable[ModuleRule], module: ModuleId) -> ModuleRule | None:
    """Return the most specific (longest-prefix) rule whose pattern matches."""
    best: ModuleRule | None = None
    best_key = (-1, -1)
    for rule in rules:
        if rule.pattern.matches(module):
            key = _specificity(rule.pattern)
            if key > best_key:
                best, best_key = rule, key
    return best
