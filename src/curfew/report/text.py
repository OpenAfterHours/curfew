"""Render check results as plain text with ``file:line:col`` locations."""

from __future__ import annotations

from pathlib import Path

from curfew.model import CheckResult, Severity, Violation
from curfew.report._color import Colorizer


def render_text(
    result: CheckResult, *, root: Path | None = None, colorizer: Colorizer | None = None
) -> str:
    """Return a human-readable, editor-clickable report."""
    color = colorizer if colorizer is not None else Colorizer(False)

    if not result.violations:
        return color.green("No violations.")

    lines: list[str] = []
    for violation in result.sorted():
        location = color.path(_format_location(violation, root))
        if violation.severity is Severity.ERROR:
            severity = color.error("error")
        else:
            severity = color.warning("warning")
        code = color.dim(f"[{violation.code}]")
        lines.append(f"{location} {severity} {code} {violation.message}")

    errors = len(result.errors)
    warnings = len(result.warnings)
    lines.append("")
    lines.append(color.bold(f"{_plural(errors, 'error')}, {_plural(warnings, 'warning')}"))
    return "\n".join(lines)


def _format_location(violation: Violation, root: Path | None) -> str:
    path: Path | str = violation.file
    if root is not None:
        try:
            path = violation.file.relative_to(root)
        except ValueError:
            path = violation.file
    # Forward slashes keep output identical across platforms (stable CI diffs).
    normalised = str(path).replace("\\", "/")
    return f"{normalised}:{violation.line}:{violation.col}"


def _plural(count: int, noun: str) -> str:
    return f"{count} {noun}" + ("" if count == 1 else "s")
