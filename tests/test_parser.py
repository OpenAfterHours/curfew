from __future__ import annotations

from pathlib import Path

from curfew.extraction.parser import parse_imports


def _write(tmp_path: Path, body: str) -> Path:
    file = tmp_path / "mod.py"
    file.write_text(body, encoding="utf-8")
    return file


def test_plain_and_dotted_imports(tmp_path: Path) -> None:
    file = _write(tmp_path, "import os\nimport a.b.c\nimport x, y\n")
    refs, diag = parse_imports(file)
    assert diag is None
    raws = sorted(r.raw for r in refs)
    assert raws == ["a.b.c", "os", "x", "y"]
    assert all(not r.is_from and r.level == 0 for r in refs)


def test_from_import_records_names_and_level(tmp_path: Path) -> None:
    file = _write(tmp_path, "from pkg.sub import a, b\nfrom ..rel import c\nfrom . import d\n")
    refs, diag = parse_imports(file)
    assert diag is None
    by_raw = {r.raw: r for r in refs}
    assert by_raw["pkg.sub"].names == ("a", "b")
    assert by_raw["pkg.sub"].level == 0
    assert by_raw["..rel"].level == 2
    assert by_raw["..rel"].module == "rel"
    assert by_raw["."].level == 1
    assert by_raw["."].module is None
    assert by_raw["."].names == ("d",)


def test_star_import(tmp_path: Path) -> None:
    file = _write(tmp_path, "from pkg import *\n")
    refs, _ = parse_imports(file)
    assert refs[0].names == ("*",)


def test_columns_are_one_based(tmp_path: Path) -> None:
    file = _write(tmp_path, "import os\n")
    refs, _ = parse_imports(file)
    assert refs[0].lineno == 1
    assert refs[0].col == 1


def test_syntax_error_yields_diagnostic(tmp_path: Path) -> None:
    file = _write(tmp_path, "def broken(:\n")
    refs, diag = parse_imports(file)
    assert refs == []
    assert diag is not None
    assert diag.code == "parse.syntax_error"
