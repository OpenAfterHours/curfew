"""Walk source roots and yield ``.py`` files in deterministic order."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path

# Directories that never contain first-party source we want to analyse.
_SKIP_DIRS = frozenset(
    {
        "__pycache__",
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        ".tox",
        ".nox",
        "node_modules",
        ".mypy_cache",
        ".ruff_cache",
        ".ty_cache",
        ".pytest_cache",
        "build",
        "dist",
        ".eggs",
    }
)


def iter_py_files(source_roots: Iterable[Path]) -> Iterator[Path]:
    """Yield every ``.py`` file under the given source roots, sorted for stability."""
    for source_root in source_roots:
        if not source_root.is_dir():
            continue
        stack = [source_root]
        while stack:
            directory = stack.pop()
            try:
                entries = sorted(directory.iterdir())
            except OSError:
                continue
            for entry in entries:
                if entry.is_dir():
                    if entry.name in _SKIP_DIRS or entry.name.startswith("."):
                        continue
                    stack.append(entry)
                elif entry.suffix == ".py":
                    yield entry
