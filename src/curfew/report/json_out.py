"""Render check results as stable JSON for CI and editor integrations."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from curfew.model import CheckResult, Violation


def render_json(result: CheckResult, *, root: Path | None = None) -> str:
    """Return a deterministic JSON document describing the violations."""
    payload: dict[str, Any] = {
        "violations": [_violation_dict(v, root) for v in result.sorted()],
        "summary": {"errors": len(result.errors), "warnings": len(result.warnings)},
    }
    return json.dumps(payload, indent=2, sort_keys=False)


def _violation_dict(violation: Violation, root: Path | None) -> dict[str, Any]:
    path: Path | str = violation.file
    if root is not None:
        try:
            path = violation.file.relative_to(root)
        except ValueError:
            path = violation.file
    return {
        "code": violation.code,
        "severity": violation.severity.value,
        "message": violation.message,
        "file": str(path).replace("\\", "/"),
        "line": violation.line,
        "col": violation.col,
        "src": violation.src,
        "dst": violation.dst,
        "member": violation.member,
        "extra": violation.extra,
    }
