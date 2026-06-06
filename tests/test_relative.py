from __future__ import annotations

from curfew.extraction.relative import resolve_relative


def test_absolute_import_returns_module() -> None:
    assert resolve_relative("pkg.mod", False, 0, "other.thing") == "other.thing"


def test_level_one_from_module() -> None:
    # Inside pkg/mod.py: `from . import x` anchors at pkg.
    assert resolve_relative("pkg.mod", False, 1, None) == "pkg"


def test_level_one_with_submodule_from_module() -> None:
    # Inside pkg/mod.py: `from .sibling import x` -> pkg.sibling.
    assert resolve_relative("pkg.mod", False, 1, "sibling") == "pkg.sibling"


def test_level_one_from_package_init() -> None:
    # Inside pkg/__init__.py (is_package): `from .sub import x` -> pkg.sub.
    assert resolve_relative("pkg", True, 1, "sub") == "pkg.sub"


def test_level_two_walks_up_one_package() -> None:
    # Inside pkg.sub.mod: `from ..core import x` -> pkg.core.
    assert resolve_relative("pkg.sub.mod", False, 2, "core") == "pkg.core"


def test_beyond_top_level_returns_none() -> None:
    # Inside pkg.sub.mod (base = [pkg, sub]); level 4 strips 3 > 2 -> escapes.
    assert resolve_relative("pkg.sub.mod", False, 4, "toofar") is None


def test_dotted_relative_module() -> None:
    assert resolve_relative("a.b.c.d", False, 2, "x.y") == "a.b.x.y"
