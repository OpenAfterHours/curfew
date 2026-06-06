"""Load and resolve curfew configuration.

Config lives in ``[tool.curfew]`` inside ``pyproject.toml`` (uv-native). An
optional standalone ``curfew.toml`` is deep-merged on top of it. Discovery of
workspace members happens here so a fully-resolved :class:`Config` carries
everything the checks need.
"""

from __future__ import annotations

import copy
import tomllib
from pathlib import Path
from typing import Any

from curfew.classify.distributions import normalize_dist
from curfew.discovery import discover
from curfew.discovery.pyproject import load_pyproject
from curfew.errors import ConfigError
from curfew.matching import compile_pattern
from curfew.model import Config, ModuleRule


def load_config(root: Path | str, *, config_path: Path | str | None = None) -> Config:
    """Build a resolved :class:`Config` for the project rooted at ``root``."""
    root = Path(root).resolve()
    raw = _read_raw(root, config_path)

    source_roots_cfg = [s for s in raw.get("source_roots", []) if isinstance(s, str)]
    members = discover(root, configured_source_roots=source_roots_cfg)

    external = raw.get("external", {}) or {}
    check = raw.get("check", {}) or {}

    return Config(
        root=root,
        members=members,
        rules=_parse_rules(raw.get("modules", {}) or {}),
        default_deny=bool(raw.get("default_deny", False)),
        check_boundaries=bool(check.get("boundaries", True)),
        check_externals=bool(check.get("externals", True)),
        source_roots=tuple((root / s).resolve() for s in source_roots_cfg),
        ignore_modules=tuple(
            compile_pattern(s) for s in raw.get("ignore_modules", []) if isinstance(s, str)
        ),
        known_first_party=tuple(s for s in raw.get("known_first_party", []) if isinstance(s, str)),
        ignore_external=frozenset(
            normalize_dist(s) for s in external.get("ignore", []) if isinstance(s, str)
        ),
        ignore_unused=frozenset(
            normalize_dist(s) for s in external.get("ignore_unused", []) if isinstance(s, str)
        ),
    )


def _read_raw(root: Path, config_path: Path | str | None) -> dict[str, Any]:
    pyproject = root / "pyproject.toml"
    base: dict[str, Any] = {}
    if pyproject.is_file():
        data = load_pyproject(pyproject)
        base = copy.deepcopy(data.get("tool", {}).get("curfew", {}) or {})

    if config_path is not None:
        override_path = Path(config_path)
        if not override_path.is_file():
            raise ConfigError(f"config file not found: {override_path}")
    else:
        override_path = root / "curfew.toml"

    if override_path.is_file():
        try:
            with override_path.open("rb") as handle:
                override = tomllib.load(handle)
        except (tomllib.TOMLDecodeError, OSError) as exc:
            raise ConfigError(f"could not read {override_path}: {exc}") from exc
        base = _deep_merge(base, override)

    return base


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        existing = result.get(key)
        if isinstance(existing, dict) and isinstance(value, dict):
            result[key] = _deep_merge(existing, value)
        else:
            result[key] = value
    return result


def _parse_rules(modules: dict[str, Any]) -> tuple[ModuleRule, ...]:
    rules: list[ModuleRule] = []
    for key, entry in modules.items():
        if not isinstance(entry, dict):
            raise ConfigError(f"[tool.curfew.modules.{key!r}] must be a table")
        interface = tuple(str(name) for name in entry.get("interface", []) or [])
        rules.append(
            ModuleRule(
                pattern=compile_pattern(key),
                depends_on=tuple(
                    compile_pattern(str(s)) for s in entry.get("depends_on", []) or []
                ),
                deprecated_on=tuple(
                    compile_pattern(str(s)) for s in entry.get("deprecated_on", []) or []
                ),
                interface=interface,
                interface_enforced=bool(entry.get("interface_enforced", bool(interface))),
            )
        )
    return tuple(rules)
