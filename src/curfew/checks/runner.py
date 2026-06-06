"""Run all configured checks and merge their results."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from curfew.checks.boundaries import check_boundaries
from curfew.checks.externals import check_externals
from curfew.checks.result import merge_results, result_from_diagnostics
from curfew.model import CheckResult, Config, Graph, Violation


def run_checks(
    graph: Graph,
    config: Config,
    *,
    build_diagnostics: Iterable[Violation] = (),
    import_map: Mapping[str, tuple[str, ...]] | None = None,
    unused_tools: bool = False,
    strict_unresolved: bool = False,
) -> CheckResult:
    """Run the boundary and external checks selected by ``config`` and merge them."""
    results: list[CheckResult] = []
    if config.check_boundaries:
        results.append(check_boundaries(graph, config))
    if config.check_externals:
        results.append(
            check_externals(
                graph,
                config,
                import_map=import_map,
                unused_tools=unused_tools,
                strict_unresolved=strict_unresolved,
            )
        )
    results.append(result_from_diagnostics(build_diagnostics))
    return merge_results(*results)
