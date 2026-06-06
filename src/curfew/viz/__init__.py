"""Offline graph renderers: Mermaid (default) and GraphViz DOT.

Both emit pure text that brings its own layout engine when rendered elsewhere —
no network, no system binary required to produce them, and no hand-rolled layout.
"""

from __future__ import annotations

from curfew.viz._view import GraphView, build_view
from curfew.viz.dot import render_dot
from curfew.viz.mermaid import render_mermaid

__all__ = ["GraphView", "build_view", "render_dot", "render_mermaid"]
