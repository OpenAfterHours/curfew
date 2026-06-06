"""Expand uv workspace members from ``[tool.uv.workspace]``.

``members`` / ``exclude`` are glob patterns relative to the workspace root. The
workspace root itself is a member when it declares ``[project]``. A project with
no ``[tool.uv.workspace]`` table is treated as a single-package project.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from curfew.errors import DiscoveryError


def find_member_dirs(root: Path, root_data: dict[str, Any]) -> tuple[list[Path], bool]:
    """Return ``(member_dirs, is_workspace)`` for the project rooted at ``root``."""
    workspace = root_data.get("tool", {}).get("uv", {}).get("workspace")

    if workspace is None:
        if "project" not in root_data:
            raise DiscoveryError(
                f"{root / 'pyproject.toml'} has neither [project] nor [tool.uv.workspace]"
            )
        return [root], False

    matched: set[Path] = set()
    for pattern in workspace.get("members", []) or []:
        for path in root.glob(pattern):
            if path.is_dir() and (path / "pyproject.toml").is_file():
                matched.add(path.resolve())

    for pattern in workspace.get("exclude", []) or []:
        for path in root.glob(pattern):
            matched.discard(path.resolve())

    # The workspace root is itself a member if it is a package.
    if "project" in root_data:
        matched.add(root)

    if not matched:
        raise DiscoveryError(f"workspace at {root} matched no members")

    return sorted(matched), True
