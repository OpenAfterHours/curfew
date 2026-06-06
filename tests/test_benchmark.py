"""Performance guard for the engine over a large synthetic module tree.

Runs as a normal correctness test under the default ``--benchmark-disable`` (the
function executes once); pass ``--benchmark-enable`` to get timings locally.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from curfew.discovery import discover
from curfew.graph import BuildResult, build_graph

PACKAGES = 25
MODULES_PER_PACKAGE = 12


def _make_tree(root: Path) -> Path:
    (root / "pyproject.toml").write_text(
        '[project]\nname = "big"\nversion = "0.0.0"\n\n[tool.curfew]\nsource_roots = ["src"]\n',
        encoding="utf-8",
    )
    pkg_root = root / "src" / "big"
    pkg_root.mkdir(parents=True)
    (pkg_root / "__init__.py").write_text("", encoding="utf-8")

    for p in range(PACKAGES):
        sub = pkg_root / f"pkg{p}"
        sub.mkdir()
        (sub / "__init__.py").write_text("", encoding="utf-8")
        for m in range(MODULES_PER_PACKAGE):
            lines = ["import os", "import json"]
            # Intra-package import to a sibling module.
            sibling = (m + 1) % MODULES_PER_PACKAGE
            lines.append(f"from big.pkg{p} import mod{sibling}")
            # Cross-package import to the next package (creates first_party_intra edges).
            if p > 0:
                lines.append(f"from big.pkg{p - 1} import mod0")
            (sub / f"mod{m}.py").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return root


@pytest.mark.benchmark
def test_build_graph_perf(
    benchmark: Callable[[Callable[[], BuildResult]], BuildResult], tmp_path: Path
) -> None:
    root = _make_tree(tmp_path)
    members = discover(root)

    result = benchmark(lambda: build_graph(members, import_map={}))

    expected_modules = PACKAGES * MODULES_PER_PACKAGE
    # All module nodes are present (plus package/ancestor nodes).
    assert len([n for n, node in result.graph.nodes.items() if node.member]) >= expected_modules
    assert result.diagnostics == ()
