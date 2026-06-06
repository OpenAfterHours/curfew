"""Read ``pyproject.toml`` and extract project name + declared dependencies.

Dependencies come from three places: ``[project.dependencies]``,
``[project.optional-dependencies]``, and PEP 735 ``[dependency-groups]``. We
parse just enough PEP 508 to recover the distribution name and extras — using the
stdlib only, since curfew must stay zero-runtime-dependency.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any

from curfew.classify.distributions import normalize_dist
from curfew.errors import ConfigError
from curfew.model import DepSpec

# A PEP 508 requirement begins with the distribution name, optionally followed by
# [extras]. Anything that does not start with a name (URLs, "-e .", include-group
# tables) is skipped.
_REQUIREMENT_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[([^\]]*)\])?")


def load_pyproject(path: Path) -> dict[str, Any]:
    """Parse a ``pyproject.toml`` file, raising :class:`ConfigError` on failure."""
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except FileNotFoundError as exc:
        raise ConfigError(f"no pyproject.toml at {path}") from exc
    except (tomllib.TOMLDecodeError, OSError) as exc:
        raise ConfigError(f"could not read {path}: {exc}") from exc


def project_name(data: dict[str, Any]) -> str | None:
    """Return the raw ``[project].name`` if present."""
    name = data.get("project", {}).get("name")
    return name if isinstance(name, str) else None


def parse_requirement(requirement: str) -> tuple[str, frozenset[str]] | None:
    """Parse a PEP 508 string into ``(normalised_dist, extras)`` or ``None``."""
    match = _REQUIREMENT_RE.match(requirement)
    if match is None:
        return None
    extras_group = match.group(2) or ""
    extras = frozenset(e.strip().lower() for e in extras_group.split(",") if e.strip())
    return normalize_dist(match.group(1)), extras


def collect_deps(data: dict[str, Any]) -> tuple[DepSpec, ...]:
    """Collect declared dependencies across project, optional, and PEP 735 groups."""
    specs: list[DepSpec] = []
    project = data.get("project", {})

    for raw in project.get("dependencies", []) or []:
        _append(specs, raw, "project")

    for group, items in (project.get("optional-dependencies", {}) or {}).items():
        for raw in items or []:
            _append(specs, raw, f"optional:{group}")

    for group, items in (data.get("dependency-groups", {}) or {}).items():
        for raw in items or []:
            # PEP 735 allows {include-group = "..."} tables; skip non-strings.
            if isinstance(raw, str):
                _append(specs, raw, f"group:{group}")

    return tuple(specs)


def _append(specs: list[DepSpec], raw: object, source: str) -> None:
    if not isinstance(raw, str):
        return
    parsed = parse_requirement(raw)
    if parsed is None:
        return
    dist, extras = parsed
    specs.append(DepSpec(raw=raw, dist=dist, extras=extras, source=source))
