"""Parse a single ``.py`` file into :class:`ImportRef` records via ``ast``.

Never imports or executes target code — a pure static parse. A file that cannot
be read or parsed yields no imports plus a warning-severity diagnostic so one bad
file never aborts the whole run.
"""

from __future__ import annotations

import ast
from pathlib import Path

from curfew.model import ImportRef, Severity, Violation


def parse_imports(file: Path) -> tuple[list[ImportRef], Violation | None]:
    """Return ``(import_refs, diagnostic_or_None)`` for one source file."""
    try:
        source = file.read_bytes()
    except OSError as exc:
        return [], _diag(file, "parse.read_error", f"could not read file: {exc}", 0, 0)

    try:
        tree = ast.parse(source, filename=str(file))
    except (SyntaxError, ValueError) as exc:
        line = getattr(exc, "lineno", None) or 0
        col = getattr(exc, "offset", None) or 0
        return [], _diag(file, "parse.syntax_error", f"could not parse: {exc}", line, col)

    refs: list[ImportRef] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                refs.append(
                    ImportRef(
                        raw=alias.name,
                        is_from=False,
                        level=0,
                        module=None,
                        names=(alias.name,),
                        lineno=node.lineno,
                        col=node.col_offset + 1,
                        file=file,
                    )
                )
        elif isinstance(node, ast.ImportFrom):
            level = node.level or 0
            refs.append(
                ImportRef(
                    raw="." * level + (node.module or ""),
                    is_from=True,
                    level=level,
                    module=node.module,
                    names=tuple(alias.name for alias in node.names),
                    lineno=node.lineno,
                    col=node.col_offset + 1,
                    file=file,
                )
            )
    return refs, None


def _diag(file: Path, code: str, message: str, line: int, col: int) -> Violation:
    return Violation(
        code=code, severity=Severity.WARNING, message=message, file=file, line=line, col=col
    )
