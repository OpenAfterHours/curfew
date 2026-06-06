from __future__ import annotations

import json
from pathlib import Path

import pytest

from curfew.cli import main


def test_version_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "curfew" in capsys.readouterr().out


def test_no_command_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    assert "usage" in capsys.readouterr().out.lower()


def test_check_boundaries_fails_on_workspace(
    workspace: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["check", "--boundaries", "--root", str(workspace), "--color", "never"])
    assert code == 1
    out = capsys.readouterr().out
    assert "boundary.disallowed" in out
    assert "acme_core.engine cannot import acme_core.internal" in out


def test_check_single_pkg_warnings_only(
    single_pkg: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # solo has no boundary rules and only warning-level findings (unresolved import,
    # beyond-top-level relative). Default exit is 0; --strict escalates to 1.
    assert main(["check", "--root", str(single_pkg), "--color", "never"]) == 0
    assert main(["check", "--root", str(single_pkg), "--strict", "--color", "never"]) == 1


def test_check_json_output(single_pkg: Path, capsys: pytest.CaptureFixture[str]) -> None:
    main(["check", "--root", str(single_pkg), "--output", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert "summary" in payload
    assert payload["summary"]["errors"] == 0


def test_show_mermaid_to_stdout(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["show", "--root", str(workspace)]) == 0
    assert capsys.readouterr().out.startswith("flowchart LR")


def test_show_writes_file(workspace: Path, tmp_path: Path) -> None:
    out = tmp_path / "graph.mmd"
    assert main(["show", "--dot", "--root", str(workspace), "-o", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith("digraph curfew {")


def test_report_lists_dependencies(single_pkg: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["report", "--root", str(single_pkg), "solo.io"]) == 0
    out = capsys.readouterr().out
    assert "solo.io" in out
    assert "solo.core" in out


def test_report_unknown_target(single_pkg: Path) -> None:
    assert main(["report", "--root", str(single_pkg), "does.not.exist"]) == 2


def test_init_scaffolds_config(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["init", "--root", str(workspace)]) == 0
    out = capsys.readouterr().out
    assert "[tool.curfew]" in out
    assert '[tool.curfew.modules."acme_core' in out
