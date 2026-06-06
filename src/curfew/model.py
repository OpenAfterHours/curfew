"""Core data model for curfew.

Every dataclass here is frozen + slotted: the engine builds these once and the
checks treat them as immutable. :class:`ImportRef` is the single source of truth
for ``file:line:col`` provenance; that location is copied verbatim into every
:class:`Violation` so each finding is independently locatable in an editor.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from pathlib import Path

ModuleId = str
"""A canonical, fully-qualified dotted module name (never ends in ``.__init__``)."""


class EdgeClass(enum.Enum):
    """How an ``importer -> imported`` edge is classified."""

    FIRST_PARTY_INTRA = "first_party_intra"  # within the same member/package
    FIRST_PARTY_CROSS = "first_party_cross"  # one workspace member importing another
    STDLIB = "stdlib"  # via sys.stdlib_module_names
    THIRD_PARTY = "third_party"  # mapped to a distribution
    UNKNOWN = "unknown"  # unresolved: not first-party, stdlib, or an installed dist


class Severity(enum.Enum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True, slots=True)
class ImportRef:
    """One raw import occurrence, pre-resolution. Carries the source location."""

    raw: str  # e.g. "..io.readers" or "sklearn.tree"
    is_from: bool  # True for `from x import y`, False for `import x`
    level: int  # ast relative-import level (0 = absolute)
    module: str | None  # ast ImportFrom.module (None for `from . import x`)
    names: tuple[str, ...]  # imported names
    lineno: int
    col: int
    file: Path


@dataclass(frozen=True, slots=True)
class Edge:
    """A resolved ``importer -> imported`` edge with provenance."""

    src: ModuleId
    dst: ModuleId  # resolved target (for external edges, the top-level import name)
    cls: EdgeClass
    ref: ImportRef  # the originating import, carries file:line:col
    dist: str | None = None  # PEP 503 dist name for third-party edges, else None
    resolved: bool = True  # False => dangling / beyond-top-level relative import


@dataclass(frozen=True, slots=True)
class DepSpec:
    """One declared dependency from a member's pyproject."""

    raw: str  # e.g. "scikit-learn>=1.3"
    dist: str  # PEP 503 normalised, e.g. "scikit-learn"
    extras: frozenset[str]
    source: str  # "project" | "optional:<group>" | "group:<name>"


@dataclass(frozen=True, slots=True)
class Member:
    """A workspace member (or the single package in a non-workspace project)."""

    name: str  # PEP 503-normalised project name
    root: Path  # the member's directory (contains its pyproject.toml)
    source_roots: tuple[Path, ...]
    declared: tuple[DepSpec, ...]
    top_level_modules: frozenset[ModuleId]  # importable top-levels this member owns


@dataclass(frozen=True, slots=True)
class Node:
    """A node in the import graph."""

    id: ModuleId
    file: Path | None  # None for namespace-package nodes and external targets
    member: str | None  # owning member name, None if external
    is_package: bool


@dataclass(frozen=True, slots=True)
class Graph:
    """The immutable import graph: nodes, edges, and both adjacency directions."""

    nodes: dict[ModuleId, Node]
    edges: tuple[Edge, ...]
    forward: dict[ModuleId, frozenset[ModuleId]]
    reverse: dict[ModuleId, frozenset[ModuleId]]


@dataclass(frozen=True, slots=True)
class ModulePattern:
    """A module matcher. ``exact_only`` matches only the prefix itself."""

    prefix: ModuleId
    exact_only: bool = False

    def matches(self, module: ModuleId) -> bool:
        if self.exact_only:
            return module == self.prefix
        # The trailing "." guard stops "rwa_calc.io" matching "rwa_calc.iolib".
        return module == self.prefix or module.startswith(self.prefix + ".")


@dataclass(frozen=True, slots=True)
class ModuleRule:
    """A boundary rule keyed on a module pattern."""

    pattern: ModulePattern
    depends_on: tuple[ModulePattern, ...] = ()
    deprecated_on: tuple[ModulePattern, ...] = ()
    interface: tuple[str, ...] = ()  # public export names; () = no interface
    interface_enforced: bool = False


@dataclass(frozen=True, slots=True)
class Config:
    """Resolved curfew configuration."""

    root: Path
    members: tuple[Member, ...] = ()
    rules: tuple[ModuleRule, ...] = ()
    default_deny: bool = False
    check_boundaries: bool = True
    check_externals: bool = True
    source_roots: tuple[Path, ...] = ()  # configured override for the root package
    ignore_modules: tuple[ModulePattern, ...] = ()  # import names never flagged unknown
    known_first_party: tuple[str, ...] = ()  # escape hatch for generated code
    ignore_external: frozenset[str] = frozenset()  # dist names never flagged undeclared
    ignore_unused: frozenset[str] = frozenset()  # dist names never flagged unused


@dataclass(frozen=True, slots=True)
class Violation:
    """A single check finding, independently locatable via ``file:line:col``."""

    code: str  # e.g. "boundary.disallowed", "ext.undeclared", "ext.leak"
    severity: Severity
    message: str
    file: Path
    line: int
    col: int
    src: ModuleId | None = None
    dst: str | None = None
    member: str | None = None
    extra: dict[str, str] = field(default_factory=dict)

    def sort_key(self) -> tuple[str, int, int, str]:
        return (str(self.file), self.line, self.col, self.code)


@dataclass(frozen=True, slots=True)
class CheckResult:
    """Aggregated violations from one or more checks."""

    violations: tuple[Violation, ...] = ()

    @property
    def ok(self) -> bool:
        """True when there are no ERROR-severity violations."""
        return not any(v.severity is Severity.ERROR for v in self.violations)

    @property
    def errors(self) -> tuple[Violation, ...]:
        return tuple(v for v in self.violations if v.severity is Severity.ERROR)

    @property
    def warnings(self) -> tuple[Violation, ...]:
        return tuple(v for v in self.violations if v.severity is Severity.WARNING)

    def sorted(self) -> tuple[Violation, ...]:
        """Violations in stable ``(file, line, col, code)`` order for CI diffs."""
        return tuple(sorted(self.violations, key=lambda v: v.sort_key()))
