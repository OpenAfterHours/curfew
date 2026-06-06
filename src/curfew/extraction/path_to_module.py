"""Map a ``.py`` file path to its canonical dotted module id."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from curfew.model import ModuleId


def path_to_module(file: Path, source_roots: Iterable[Path]) -> ModuleId | None:
    """Resolve ``file`` to a dotted module id relative to its source root.

    - The *longest* matching source root wins (so multiple roots never collide).
    - ``pkg/__init__.py`` -> ``pkg`` (a package node, never ``pkg.__init__``).
    - Files with a non-identifier path segment (data dirs, ``legacy-pkg/``) are
      skipped by returning ``None``.
    """
    best_rel: tuple[Path, int] | None = None
    for source_root in source_roots:
        try:
            rel = file.relative_to(source_root)
        except ValueError:
            continue
        depth = len(source_root.parts)
        if best_rel is None or depth > best_rel[1]:
            best_rel = (rel, depth)

    if best_rel is None:
        return None

    parts = list(best_rel[0].parts)
    last = parts[-1]
    if last == "__init__.py":
        parts = parts[:-1]
    elif last.endswith(".py"):
        parts[-1] = last[:-3]
    else:
        return None

    if not parts or any(not part.isidentifier() for part in parts):
        return None
    return ".".join(parts)
