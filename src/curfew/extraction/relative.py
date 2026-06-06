"""Resolve relative imports to an absolute module, mirroring CPython.

This follows the same arithmetic as ``importlib._bootstrap._resolve_name``:
``level`` counts dots, the anchor is the importing module's package, and a
``level`` that walks past the top-level package is "beyond top level".
"""

from __future__ import annotations

from curfew.model import ModuleId


def resolve_relative(
    current_module: ModuleId, is_package: bool, level: int, module: str | None
) -> ModuleId | None:
    """Resolve a relative import to its absolute base module.

    Returns the absolute module the ``from`` clause refers to (for
    ``from . import x`` that is the anchor package itself), or ``None`` if the
    import escapes the top-level package.
    """
    if level <= 0:
        return module

    parts = current_module.split(".")
    # `from .x import y` inside pkg/__init__.py anchors at pkg; inside pkg/mod.py
    # it also anchors at pkg (drop the leaf module name first).
    base = parts if is_package else parts[:-1]

    strip = level - 1
    if strip > len(base):
        return None  # beyond top-level

    anchor = base[: len(base) - strip]
    tail = module.split(".") if module else []
    target = anchor + tail
    if not target:
        return None  # e.g. `from . import x` that resolved to nothing
    return ".".join(target)
