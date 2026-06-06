"""Command-line entry point for curfew.

Subcommands: ``check`` (CI gate), ``show`` (offline graph), ``report`` (deps /
dependents), and ``init`` (scaffold config). Exit codes: 0 ok, 1 violations,
2 config/discovery error, 3 internal error. There is no ``--web`` and no remote
anything.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from curfew import __version__
from curfew.checks.runner import run_checks
from curfew.config import load_config
from curfew.errors import CurfewError
from curfew.extraction.path_to_module import path_to_module
from curfew.graph import ancestors, build_graph, descendants
from curfew.graph.build import BuildResult
from curfew.matching import compile_pattern
from curfew.model import Config, Graph, ModuleId, ModulePattern
from curfew.report._color import make_colorizer
from curfew.report.json_out import render_json
from curfew.report.text import render_text
from curfew.scaffold import render_config_toml
from curfew.viz.dot import render_dot
from curfew.viz.mermaid import render_mermaid

EXIT_OK = 0
EXIT_VIOLATIONS = 1
EXIT_CONFIG_ERROR = 2
EXIT_INTERNAL = 3


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="curfew",
        description="Local-first Python dependency & module-boundary checker.",
    )
    parser.add_argument("--version", action="version", version=f"curfew {__version__}")
    sub = parser.add_subparsers(dest="command")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=".", help="project root (default: current directory)")
    common.add_argument("--config", default=None, help="path to a curfew.toml override")

    check = sub.add_parser("check", parents=[common], help="run configured checks (CI gate)")
    check.add_argument("--boundaries", action="store_true", help="run only the boundary check")
    check.add_argument("--externals", action="store_true", help="run only the external check")
    check.add_argument("--strict", action="store_true", help="treat warnings as errors")
    check.add_argument(
        "--strict-unresolved", action="store_true", help="treat unresolved imports as errors"
    )
    check.add_argument(
        "--unused-tools", action="store_true", help="also flag unused dev/optional-group deps"
    )
    check.add_argument("--output", choices=["text", "json"], default="text")
    check.add_argument("--color", choices=["auto", "always", "never"], default="auto")
    check.set_defaults(func=cmd_check)

    show = sub.add_parser("show", parents=[common], help="emit the dependency graph (offline)")
    fmt = show.add_mutually_exclusive_group()
    fmt.add_argument("--mermaid", action="store_const", dest="format", const="mermaid")
    fmt.add_argument("--dot", action="store_const", dest="format", const="dot")
    show.set_defaults(format="mermaid")
    show.add_argument("-o", "--out", default=None, help="write to PATH instead of stdout")
    show.add_argument("--direction", choices=["LR", "TB", "RL", "BT"], default="LR")
    show.add_argument("--third-party", dest="third_party", action="store_true")
    show.add_argument("--stdlib", action="store_true")
    show.add_argument("--unknown", action="store_true")
    show.add_argument("paths", nargs="*", help="optional module/path filters")
    show.set_defaults(func=cmd_show)

    report = sub.add_parser("report", parents=[common], help="show dependencies and dependents")
    report.add_argument("target", help="a module name or a path to a .py file")
    report.add_argument("--output", choices=["text", "json"], default="text")
    report.set_defaults(func=cmd_report)

    init = sub.add_parser("init", parents=[common], help="scaffold a [tool.curfew] config")
    init.set_defaults(func=cmd_init)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    func = getattr(args, "func", None)
    if func is None:
        parser.print_help()
        return EXIT_OK
    try:
        return int(func(args))
    except CurfewError as exc:
        print(f"curfew: {exc}", file=sys.stderr)
        return exc.exit_code
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        if os.environ.get("CURFEW_DEBUG"):
            raise
        print(f"curfew: internal error: {exc}", file=sys.stderr)
        return EXIT_INTERNAL


def _build(args: argparse.Namespace) -> tuple[Config, BuildResult]:
    config = load_config(args.root, config_path=args.config)
    built = build_graph(config.members, known_first_party=config.known_first_party)
    return config, built


def cmd_check(args: argparse.Namespace) -> int:
    config, built = _build(args)

    # --boundaries / --externals select a subset; neither flag means use config.
    if args.boundaries or args.externals:
        config = dataclasses.replace(
            config, check_boundaries=args.boundaries, check_externals=args.externals
        )

    result = run_checks(
        built.graph,
        config,
        build_diagnostics=built.diagnostics,
        unused_tools=args.unused_tools,
        strict_unresolved=args.strict_unresolved,
    )

    if args.output == "json":
        print(render_json(result, root=config.root))
    else:
        colorizer = make_colorizer(sys.stdout, args.color)
        print(render_text(result, root=config.root, colorizer=colorizer))

    if result.errors:
        return EXIT_VIOLATIONS
    if args.strict and result.warnings:
        return EXIT_VIOLATIONS
    return EXIT_OK


def cmd_show(args: argparse.Namespace) -> int:
    config, built = _build(args)
    focus = _focus_patterns(args.paths, config, built.graph)

    if args.format == "dot":
        output = render_dot(
            built.graph,
            rankdir=args.direction,
            third_party=args.third_party,
            stdlib=args.stdlib,
            unknown=args.unknown,
            focus=focus,
        )
    else:
        output = render_mermaid(
            built.graph,
            direction=args.direction,
            third_party=args.third_party,
            stdlib=args.stdlib,
            unknown=args.unknown,
            focus=focus,
        )

    if args.out:
        out_path = Path(args.out)
        out_path.write_text(output + "\n", encoding="utf-8")
        print(f"wrote {out_path}", file=sys.stderr)
    else:
        print(output)
    return EXIT_OK


def cmd_report(args: argparse.Namespace) -> int:
    config, built = _build(args)
    graph = built.graph
    module = _resolve_target(args.target, config, graph)
    if module is None:
        print(f"curfew: '{args.target}' is not a known module", file=sys.stderr)
        return EXIT_CONFIG_ERROR

    direct_deps = sorted(graph.forward.get(module, frozenset()))
    direct_dependents = sorted(graph.reverse.get(module, frozenset()))
    transitive_deps = descendants(graph, module)
    transitive_dependents = ancestors(graph, module)

    if args.output == "json":
        print(
            json.dumps(
                {
                    "module": module,
                    "dependencies": direct_deps,
                    "dependents": direct_dependents,
                    "transitive_dependencies": sorted(transitive_deps),
                    "transitive_dependents": sorted(transitive_dependents),
                },
                indent=2,
            )
        )
        return EXIT_OK

    colorizer = make_colorizer(sys.stdout, "auto")
    lines = [colorizer.bold(module)]
    lines.append(f"  dependencies ({len(direct_deps)} direct, {len(transitive_deps)} transitive):")
    lines.extend(f"    - {dep}" for dep in direct_deps)
    lines.append(
        f"  dependents ({len(direct_dependents)} direct, {len(transitive_dependents)} transitive):"
    )
    lines.extend(f"    - {dep}" for dep in direct_dependents)
    print("\n".join(lines))
    return EXIT_OK


def cmd_init(args: argparse.Namespace) -> int:
    config, built = _build(args)
    print(render_config_toml(config, built.graph))
    return EXIT_OK


def _focus_patterns(
    paths: Sequence[str], config: Config, graph: Graph
) -> tuple[ModulePattern, ...]:
    patterns: list[ModulePattern] = []
    for raw in paths:
        module = _resolve_target(raw, config, graph)
        patterns.append(compile_pattern(module if module is not None else raw))
    return tuple(patterns)


def _resolve_target(target: str, config: Config, graph: Graph) -> ModuleId | None:
    if target in graph.nodes:
        return target
    candidate = Path(target)
    if candidate.suffix == ".py" or candidate.exists():
        resolved = candidate.resolve()
        for member in config.members:
            module = path_to_module(resolved, member.source_roots)
            if module is not None:
                return module
    return None
