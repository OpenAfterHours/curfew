"""Checks: rule-sets evaluated over the classified edges of the import graph."""

from __future__ import annotations

from curfew.checks.boundaries import check_boundaries
from curfew.checks.externals import check_externals
from curfew.checks.result import merge_results, result_from_diagnostics
from curfew.checks.runner import run_checks

__all__ = [
    "check_boundaries",
    "check_externals",
    "merge_results",
    "result_from_diagnostics",
    "run_checks",
]
