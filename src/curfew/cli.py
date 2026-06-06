"""Command-line entry point for curfew.

Phase 1 stub: only ``--version`` and ``--help`` are wired up. The ``check`` /
``show`` / ``report`` / ``init`` subcommands are implemented in Phase 6.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from curfew import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="curfew",
        description="Local-first Python dependency & module-boundary checker.",
    )
    parser.add_argument("--version", action="version", version=f"curfew {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    parser.parse_args(argv)
    parser.print_help()
    return 0
