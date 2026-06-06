"""Classify a resolved import target into an :class:`EdgeClass`.

First-party membership is decided by *node ownership first* — never by name
heuristics. ``known_first_party`` is only an escape hatch for code generated
outside the discovered source roots.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from curfew.classify.distributions import choose_dist
from curfew.classify.stdlib import is_stdlib
from curfew.model import EdgeClass, ModuleId, Node


@dataclass(slots=True)
class ClassifierContext:
    """Everything needed to classify a target, assembled once per build."""

    first_party: dict[ModuleId, Node]  # discovered + synthesized first-party nodes
    top_level_owner: dict[str, str]  # owned top-level name -> member name
    declared_by_member: dict[str, frozenset[str]]  # member -> declared dist names
    known_first_party: frozenset[str]  # escape hatch top-level names
    import_map: Mapping[str, tuple[str, ...]]  # import name -> dists (normalised)


def classify_target(
    ctx: ClassifierContext, dst: ModuleId, src_owner: str | None
) -> tuple[EdgeClass, str | None]:
    """Return ``(edge_class, dist)``; ``dist`` is set only for THIRD_PARTY edges."""
    top = dst.split(".", 1)[0]

    owner: str | None = None
    first_party = True
    node = ctx.first_party.get(dst)
    if node is not None:
        owner = node.member
    elif top in ctx.top_level_owner:
        owner = ctx.top_level_owner[top]
    elif top in ctx.known_first_party:
        owner = src_owner
    else:
        first_party = False

    if first_party:
        if owner is not None and owner == src_owner:
            return EdgeClass.FIRST_PARTY_INTRA, None
        return EdgeClass.FIRST_PARTY_CROSS, None

    if is_stdlib(top):
        return EdgeClass.STDLIB, None

    dists = ctx.import_map.get(top)
    if dists:
        declared = ctx.declared_by_member.get(src_owner or "", frozenset())
        return EdgeClass.THIRD_PARTY, choose_dist(dists, declared)

    return EdgeClass.UNKNOWN, None
