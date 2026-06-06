"""Aggregate and combine :class:`CheckResult` values."""

from __future__ import annotations

from collections.abc import Iterable

from curfew.model import CheckResult, Violation


def merge_results(*results: CheckResult) -> CheckResult:
    """Concatenate the violations of several results into one."""
    violations: tuple[Violation, ...] = ()
    for result in results:
        violations += result.violations
    return CheckResult(violations=violations)


def result_from_diagnostics(diagnostics: Iterable[Violation]) -> CheckResult:
    """Wrap engine build diagnostics as a :class:`CheckResult`."""
    return CheckResult(violations=tuple(diagnostics))
