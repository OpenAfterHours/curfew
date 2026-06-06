from __future__ import annotations

from curfew.matching import compile_pattern, matches_any, rule_for
from curfew.model import ModuleRule


def test_plain_pattern_is_prefix() -> None:
    pattern = compile_pattern("pkg.core")
    assert pattern.matches("pkg.core")
    assert pattern.matches("pkg.core.sub")
    assert not pattern.matches("pkg.coreutils")  # the "." guard
    assert not pattern.exact_only


def test_exact_pattern() -> None:
    pattern = compile_pattern("pkg.core!")
    assert pattern.exact_only
    assert pattern.matches("pkg.core")
    assert not pattern.matches("pkg.core.sub")


def test_subtree_sugar() -> None:
    pattern = compile_pattern("pkg.core.*")
    assert pattern.prefix == "pkg.core"
    assert pattern.matches("pkg.core.sub")
    assert pattern.matches("pkg.core")


def test_rule_for_longest_prefix_wins() -> None:
    rules = [
        ModuleRule(pattern=compile_pattern("pkg")),
        ModuleRule(pattern=compile_pattern("pkg.core")),
        ModuleRule(pattern=compile_pattern("pkg.core.deep")),
    ]
    chosen = rule_for(rules, "pkg.core.sub")
    assert chosen is not None
    assert chosen.pattern.prefix == "pkg.core"


def test_rule_for_exact_beats_prefix_on_tie() -> None:
    rules = [
        ModuleRule(pattern=compile_pattern("pkg.core")),
        ModuleRule(pattern=compile_pattern("pkg.core!")),
    ]
    chosen = rule_for(rules, "pkg.core")
    assert chosen is not None
    assert chosen.pattern.exact_only


def test_matches_any() -> None:
    patterns = [compile_pattern("a.b"), compile_pattern("c.d")]
    assert matches_any(patterns, "a.b.x")
    assert not matches_any(patterns, "e.f")
