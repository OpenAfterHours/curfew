"""Infer a baseline ``[tool.curfew]`` config from the current import structure.

Used by ``curfew init`` to make adoption incremental: it proposes one module per
second-level package and fills each ``depends_on`` with the first-party
dependencies that already exist, so the generated config passes on day one and
can be tightened from there.
"""

from __future__ import annotations

from curfew.model import Config, EdgeClass, Graph, ModuleId

_FIRST_PARTY = (EdgeClass.FIRST_PARTY_INTRA, EdgeClass.FIRST_PARTY_CROSS)


def infer_modules(graph: Graph) -> dict[ModuleId, list[ModuleId]]:
    """Return ``{module: sorted depends_on}`` at second-level-package granularity."""
    units = _units(graph)
    units_by_len = sorted(units, key=len, reverse=True)

    def unit_of(node: ModuleId) -> ModuleId | None:
        for unit in units_by_len:
            if node == unit or node.startswith(unit + "."):
                return unit
        return None

    depends: dict[ModuleId, set[ModuleId]] = {unit: set() for unit in units}
    for edge in graph.edges:
        if edge.cls not in _FIRST_PARTY:
            continue
        src_unit = unit_of(edge.src)
        dst_unit = unit_of(edge.dst)
        if src_unit is not None and dst_unit is not None and src_unit != dst_unit:
            depends[src_unit].add(dst_unit)

    return {unit: sorted(depends[unit]) for unit in sorted(units)}


def render_config_toml(config: Config, graph: Graph) -> str:
    """Render a suggested ``[tool.curfew]`` TOML block for ``curfew init``."""
    modules = infer_modules(graph)
    lines = ["[tool.curfew]"]

    source_roots = _source_roots(config)
    if source_roots is not None:
        rendered = ", ".join(f'"{root}"' for root in source_roots)
        lines.append(f"source_roots = [{rendered}]")
    lines.append("")

    if not modules:
        lines.append("# No first-party packages were detected to scaffold rules for.")
        return "\n".join(lines)

    for module, depends_on in modules.items():
        lines.append(f'[tool.curfew.modules."{module}"]')
        rendered = ", ".join(f'"{dep}"' for dep in depends_on)
        lines.append(f"depends_on = [{rendered}]")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _units(graph: Graph) -> set[ModuleId]:
    first_party = [node_id for node_id, node in graph.nodes.items() if node.member is not None]
    tops = {node_id for node_id in first_party if "." not in node_id}

    units: set[ModuleId] = set()
    for node_id in first_party:
        parts = node_id.split(".")
        if len(parts) >= 2:
            units.add(".".join(parts[:2]))

    # Top-level packages/modules with no second-level children become units themselves.
    for top in tops:
        if not any(node_id.startswith(top + ".") for node_id in first_party):
            units.add(top)

    return units


def _source_roots(config: Config) -> list[str] | None:
    if len(config.members) != 1:
        return None  # workspace: source roots are auto-detected per member
    roots = config.members[0].source_roots
    if len(roots) == 1 and roots[0].name == "src":
        return ["src"]
    return None
