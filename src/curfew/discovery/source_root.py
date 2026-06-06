"""Locate a member's source root(s).

Prefer an explicit configuration, then a ``src/`` layout (the OpenAfterHours
convention), then fall back to the member root for a flat layout.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path


def infer_source_roots(member_root: Path, configured: Sequence[str] = ()) -> tuple[Path, ...]:
    """Return the source roots for a member directory."""
    if configured:
        return tuple((member_root / entry).resolve() for entry in configured)

    src = member_root / "src"
    if src.is_dir() and _has_python_payload(src):
        return (src.resolve(),)

    return (member_root.resolve(),)


def _has_python_payload(directory: Path) -> bool:
    try:
        entries = list(directory.iterdir())
    except OSError:
        return False
    return any(entry.is_dir() or entry.suffix == ".py" for entry in entries)


def top_level_modules(source_roots: Sequence[Path]) -> frozenset[str]:
    """Importable top-level module/package names directly under the source roots."""
    tops: set[str] = set()
    for source_root in source_roots:
        if not source_root.is_dir():
            continue
        try:
            entries = list(source_root.iterdir())
        except OSError:
            continue
        for entry in entries:
            if entry.is_dir():
                if entry.name.isidentifier() and entry.name != "__pycache__":
                    tops.add(entry.name)
            elif entry.suffix == ".py" and entry.stem.isidentifier() and entry.stem != "__init__":
                tops.add(entry.stem)
    return frozenset(tops)
