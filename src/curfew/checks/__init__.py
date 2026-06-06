"""Checks: rule-sets evaluated over the classified edges of the import graph."""

from __future__ import annotations

from curfew.checks.boundaries import check_boundaries
from curfew.checks.result import merge_results, result_from_diagnostics

__all__ = ["check_boundaries", "merge_results", "result_from_diagnostics"]
