from __future__ import annotations

from pathlib import Path

from curfew.extraction.path_to_module import path_to_module


def test_simple_module(tmp_path: Path) -> None:
    src = tmp_path / "src"
    file = src / "pkg" / "mod.py"
    assert path_to_module(file, [src]) == "pkg.mod"


def test_init_becomes_package(tmp_path: Path) -> None:
    src = tmp_path / "src"
    file = src / "pkg" / "sub" / "__init__.py"
    assert path_to_module(file, [src]) == "pkg.sub"


def test_bare_top_level_module(tmp_path: Path) -> None:
    src = tmp_path / "src"
    assert path_to_module(src / "foo.py", [src]) == "foo"


def test_longest_source_root_wins(tmp_path: Path) -> None:
    outer = tmp_path
    inner = tmp_path / "src"
    file = inner / "pkg" / "mod.py"
    # Both roots match; the longer (inner) one wins, so we don't get "src.pkg.mod".
    assert path_to_module(file, [outer, inner]) == "pkg.mod"


def test_non_identifier_segment_skipped(tmp_path: Path) -> None:
    src = tmp_path / "src"
    file = src / "legacy-pkg" / "mod.py"
    assert path_to_module(file, [src]) is None


def test_file_outside_roots_is_none(tmp_path: Path) -> None:
    assert path_to_module(tmp_path / "other" / "mod.py", [tmp_path / "src"]) is None
