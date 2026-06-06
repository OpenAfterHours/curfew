"""Standard-library membership, by top-level module token.

``sys.stdlib_module_names`` holds *top-level* names only, so we always test the
first dotted component (``xml.etree`` -> ``xml``). The set is frozen per
interpreter version; curfew targets 3.11+ and documents this.
"""

from __future__ import annotations

import sys

_STDLIB: frozenset[str] = frozenset(sys.stdlib_module_names)


def is_stdlib(top_level: str) -> bool:
    """True if ``top_level`` is a standard-library top-level module name."""
    return top_level in _STDLIB
