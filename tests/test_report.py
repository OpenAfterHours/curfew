from __future__ import annotations

import json
from pathlib import Path

from curfew.model import CheckResult, Severity, Violation
from curfew.report._color import Colorizer
from curfew.report.json_out import render_json
from curfew.report.text import render_text


def _result() -> CheckResult:
    return CheckResult(
        violations=(
            Violation(
                code="boundary.disallowed",
                severity=Severity.ERROR,
                message="a cannot import b",
                file=Path("/repo/src/a.py"),
                line=12,
                col=5,
                src="a",
                dst="b",
            ),
            Violation(
                code="ext.unused",
                severity=Severity.WARNING,
                message="click is declared but never imported",
                file=Path("/repo/pyproject.toml"),
                line=1,
                col=1,
            ),
        )
    )


def test_text_contains_location_and_code() -> None:
    text = render_text(_result(), root=Path("/repo"))
    assert "src/a.py:12:5" in text
    assert "[boundary.disallowed]" in text
    assert "1 error, 1 warning" in text


def test_text_no_violations() -> None:
    assert render_text(CheckResult()) == "No violations."


def test_text_color_adds_ansi() -> None:
    text = render_text(_result(), colorizer=Colorizer(True))
    assert "\033[" in text


def test_json_schema_and_counts() -> None:
    payload = json.loads(render_json(_result(), root=Path("/repo")))
    assert payload["summary"] == {"errors": 1, "warnings": 1}
    boundary = next(v for v in payload["violations"] if v["code"] == "boundary.disallowed")
    assert boundary["file"] == "src/a.py"  # relativised, forward slashes
    assert boundary["line"] == 12
    assert boundary["severity"] == "error"
