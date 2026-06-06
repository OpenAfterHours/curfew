"""Output sinks: plain text (optionally coloured) and stable JSON."""

from __future__ import annotations

from curfew.report.json_out import render_json
from curfew.report.text import render_text

__all__ = ["render_json", "render_text"]
