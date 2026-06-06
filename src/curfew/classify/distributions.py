"""Distribution-name handling and the import-name -> distribution bridge.

The *only* bridge between an import name (``yaml``) and a distribution name
(``PyYAML``) is :func:`importlib.metadata.packages_distributions`. We never guess
``import_name == dist.replace('-', '_')`` because it is wrong for PyYAML->yaml,
scikit-learn->sklearn, beautifulsoup4->bs4, and many others.

All distribution names are normalised per PEP 503 so comparisons against declared
dependencies are apples-to-apples.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Iterable
from importlib import metadata

_NORMALISE_RE = re.compile(r"[-_.]+")


def normalize_dist(name: str) -> str:
    """Normalise a distribution name per PEP 503 (lowercase, runs of -_. -> -)."""
    return _NORMALISE_RE.sub("-", name.strip()).lower()


@functools.cache
def import_to_dists() -> dict[str, tuple[str, ...]]:
    """Map each importable top-level name to its PEP 503-normalised distributions.

    Reflects the environment curfew is running in. Cached for the process; for the
    shared venv of a uv workspace this is exactly what enables leak detection.
    """
    raw = metadata.packages_distributions()
    return {top: tuple(sorted({normalize_dist(d) for d in dists})) for top, dists in raw.items()}


def choose_dist(candidates: Iterable[str], declared: frozenset[str]) -> str:
    """Pick a single distribution for an import name that maps to several.

    Prefer a candidate the importer actually declared; otherwise pick
    deterministically (sorted) so output is stable. Inputs are assumed normalised.
    """
    ranked = sorted(candidates)
    declared_hits = [d for d in ranked if d in declared]
    if declared_hits:
        return declared_hits[0]
    return ranked[0]
