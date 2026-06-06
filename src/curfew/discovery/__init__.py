"""Project discovery: workspace members, their source roots, and declared deps."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from curfew.classify.distributions import normalize_dist
from curfew.discovery.pyproject import collect_deps, load_pyproject, project_name
from curfew.discovery.source_root import infer_source_roots, top_level_modules
from curfew.discovery.workspace import find_member_dirs
from curfew.errors import DiscoveryError
from curfew.model import Member

__all__ = ["discover"]


def discover(root: Path, *, configured_source_roots: Sequence[str] = ()) -> tuple[Member, ...]:
    """Discover all members of the project (or workspace) rooted at ``root``.

    ``configured_source_roots`` (from ``[tool.curfew].source_roots``) applies only
    to the workspace root member; workspace siblings infer their own layout.
    """
    root = root.resolve()
    root_data = load_pyproject(root / "pyproject.toml")
    member_dirs, _is_workspace = find_member_dirs(root, root_data)

    members: list[Member] = []
    top_level_owner: dict[str, str] = {}

    for member_dir in member_dirs:
        data = root_data if member_dir == root else load_pyproject(member_dir / "pyproject.toml")
        name = normalize_dist(project_name(data) or member_dir.name)
        configured = configured_source_roots if member_dir == root else ()
        source_roots = infer_source_roots(member_dir, configured)
        tops = top_level_modules(source_roots)

        for top in tops:
            existing = top_level_owner.get(top)
            if existing is not None and existing != name:
                raise DiscoveryError(
                    f"top-level module {top!r} is owned by both {existing!r} and {name!r} "
                    "(overlapping source roots)"
                )
            top_level_owner[top] = name

        members.append(
            Member(
                name=name,
                root=member_dir,
                source_roots=source_roots,
                declared=collect_deps(data),
                top_level_modules=tops,
            )
        )

    return tuple(members)
