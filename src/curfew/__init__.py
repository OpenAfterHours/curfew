"""curfew — a local-first Python dependency & module-boundary checker.

Public API is re-exported here as the engine is built up. See ``curfew.model``
for the core data types and ``curfew.cli`` for the command-line entry point.
"""

from __future__ import annotations

from curfew.checks import run_checks
from curfew.config import load_config
from curfew.discovery import discover
from curfew.graph import build_graph

__version__ = "0.1.0"

__all__ = ["__version__", "build_graph", "discover", "load_config", "run_checks"]
