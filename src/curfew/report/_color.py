"""Minimal, dependency-free ANSI colouring.

Colour is honoured only when the stream is a TTY (or forced), and is suppressed
by ``NO_COLOR`` or ``--color never``. The optional ``[rich]`` extra is not
required: this keeps curfew zero-runtime-dependency while still giving coloured
output. If ``rich`` is installed it can be used by callers for nicer rendering,
but nothing here depends on it.
"""

from __future__ import annotations

import os
import sys
from typing import IO

_CODES = {
    "reset": "\033[0m",
    "bold": "\033[1m",
    "dim": "\033[2m",
    "red": "\033[31m",
    "yellow": "\033[33m",
    "green": "\033[32m",
    "cyan": "\033[36m",
}


class Colorizer:
    """Wraps text in ANSI codes when enabled; a no-op otherwise."""

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def _wrap(self, text: str, *styles: str) -> str:
        if not self.enabled:
            return text
        prefix = "".join(_CODES[style] for style in styles)
        return f"{prefix}{text}{_CODES['reset']}"

    def error(self, text: str) -> str:
        return self._wrap(text, "red", "bold")

    def warning(self, text: str) -> str:
        return self._wrap(text, "yellow")

    def path(self, text: str) -> str:
        return self._wrap(text, "cyan")

    def dim(self, text: str) -> str:
        return self._wrap(text, "dim")

    def bold(self, text: str) -> str:
        return self._wrap(text, "bold")

    def green(self, text: str) -> str:
        return self._wrap(text, "green")


def should_color(stream: IO[str], mode: str = "auto") -> bool:
    """Decide whether to emit colour for ``stream`` given the colour ``mode``."""
    if mode == "always":
        return True
    if mode == "never":
        return False
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    isatty = getattr(stream, "isatty", None)
    return bool(isatty()) if callable(isatty) else False


def make_colorizer(stream: IO[str] | None = None, mode: str = "auto") -> Colorizer:
    """Construct a :class:`Colorizer` appropriate for ``stream`` and ``mode``."""
    target = stream if stream is not None else sys.stdout
    return Colorizer(should_color(target, mode))
