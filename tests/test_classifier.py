from __future__ import annotations

from curfew.classify.classifier import ClassifierContext, classify_target
from curfew.model import EdgeClass, Node


def _ctx(import_map: dict[str, tuple[str, ...]]) -> ClassifierContext:
    nodes = {
        "acme_core": Node("acme_core", None, "acme-core", True),
        "acme_core.engine": Node("acme_core.engine", None, "acme-core", False),
        "acme_web": Node("acme_web", None, "acme-web", True),
        "acme_web.app": Node("acme_web.app", None, "acme-web", False),
    }
    return ClassifierContext(
        first_party=nodes,
        top_level_owner={"acme_core": "acme-core", "acme_web": "acme-web"},
        declared_by_member={"acme-core": frozenset({"requests"}), "acme-web": frozenset()},
        known_first_party=frozenset(),
        import_map=import_map,
    )


def test_intra_vs_cross(import_map: dict[str, tuple[str, ...]]) -> None:
    ctx = _ctx(import_map)
    assert classify_target(ctx, "acme_core.engine", "acme-core") == (
        EdgeClass.FIRST_PARTY_INTRA,
        None,
    )
    assert classify_target(ctx, "acme_core.engine", "acme-web") == (
        EdgeClass.FIRST_PARTY_CROSS,
        None,
    )


def test_stdlib(import_map: dict[str, tuple[str, ...]]) -> None:
    assert classify_target(_ctx(import_map), "json", "acme-core") == (EdgeClass.STDLIB, None)
    assert classify_target(_ctx(import_map), "xml.etree.ElementTree", "acme-core") == (
        EdgeClass.STDLIB,
        None,
    )


def test_third_party(import_map: dict[str, tuple[str, ...]]) -> None:
    assert classify_target(_ctx(import_map), "requests", "acme-core") == (
        EdgeClass.THIRD_PARTY,
        "requests",
    )
    assert classify_target(_ctx(import_map), "bs4", "acme-web") == (
        EdgeClass.THIRD_PARTY,
        "beautifulsoup4",
    )


def test_submodule_keys_on_top_level(import_map: dict[str, tuple[str, ...]]) -> None:
    cls, dist = classify_target(_ctx(import_map), "yaml.loader", "acme-core")
    assert cls is EdgeClass.THIRD_PARTY
    assert dist == "pyyaml"


def test_multi_dist_prefers_declared(import_map: dict[str, tuple[str, ...]]) -> None:
    ctx = _ctx(import_map)
    # google maps to two dists; with neither declared we pick deterministically.
    cls, dist = classify_target(ctx, "google.cloud", "acme-web")
    assert cls is EdgeClass.THIRD_PARTY
    assert dist == "google-api-core"  # sorted()[0]


def test_unknown(import_map: dict[str, tuple[str, ...]]) -> None:
    assert classify_target(_ctx(import_map), "nonexistent_xyz", "acme-core") == (
        EdgeClass.UNKNOWN,
        None,
    )


def test_top_level_owner_for_undiscovered_submodule(import_map: dict[str, tuple[str, ...]]) -> None:
    # acme_core.generated is not a discovered node, but acme_core is an owned top-level.
    cls, _ = classify_target(_ctx(import_map), "acme_core.generated", "acme-web")
    assert cls is EdgeClass.FIRST_PARTY_CROSS
