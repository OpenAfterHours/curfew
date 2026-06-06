"""Exception hierarchy for curfew.

Each error carries the process ``exit_code`` the CLI should return when it
propagates to the top level. Check *violations* are not errors — they are data
(:class:`~curfew.model.Violation`) and drive exit code 1 separately.
"""

from __future__ import annotations


class CurfewError(Exception):
    """Base class for all curfew errors. Defaults to the 'internal' exit code."""

    exit_code: int = 3


class ConfigError(CurfewError):
    """Malformed or contradictory configuration."""

    exit_code = 2


class DiscoveryError(CurfewError):
    """Workspace/member discovery failed (e.g. overlapping source roots)."""

    exit_code = 2
