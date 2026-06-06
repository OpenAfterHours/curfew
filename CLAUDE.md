# CLAUDE.md — conventions for working on `curfew`

`curfew` is a **local-first Python dependency & module-boundary checker** — an
opinionated alternative to `tach`, published under the **OpenAfterHours** org.
Read this before making changes so future sessions stay aligned.

## Why curfew exists

`tach`'s graph visualisation either uploads your module structure to a remote web
viewer (`tach show --web`) or emits GraphViz DOT that needs the GraphViz binary
installed. Neither is acceptable in a locked-down bank/regulatory environment.
`curfew` keeps everything on the machine, needs no system binary, and folds two
checks into one static import-graph engine:

1. **Module boundaries** — enforce which first-party modules may import which.
2. **External / workspace validation** — per package: undeclared third-party
   imports, declared-but-unused deps, and **uv workspace leakage** (a member
   importing a distribution that only resolves because a *sibling* member
   declared it in the shared environment).

## Core principles (non-negotiable)

- **Local by construction.** No network calls, ever, at runtime. No telemetry,
  no remote rendering, no "phone home". This is the headline differentiator.
- **Zero runtime dependencies.** The engine and CLI run on the standard library
  alone. Colour/pretty output lives behind an optional `[rich]` extra only.
  Never add a runtime dependency to `[project.dependencies]`.
- **No mandatory binaries for the graph.** Default graph output is **Mermaid**
  (renders in GitHub and Zensical/MkDocs with nothing installed). **DOT** is
  offered for those who happen to have GraphViz, but is never required.
  There is no `--web` and no `--html`; no remote anything.
- **Don't hand-roll graph layout.** Emit to formats that bring their own layout
  engine (Mermaid, DOT). Do not attempt Sugiyama/layered layout by hand.
- **Correctness first, speed second.** It's a CI gate; pure-Python correctness
  comes before any optimisation. A Rust extension is a possible *later* step.
- **Static only.** Never import or execute target code — parse with `ast`.
- **Python 3.11+** (for `tomllib`).

## Architecture

Single import graph underpins both checks. Build once, classify every edge, run
each check as a rule-set over the relevant edge classes.

```
discovery  -> extraction -> classify -> graph   (the engine, immutable Graph)
                                          |
                                checks/  (consume Graph + Config)
                                report/  viz/   (pure sinks)
```

- `model.py` — all frozen+slotted dataclasses. `ImportRef` is the single source
  of truth for `file:line:col`; that location is copied into every `Violation`.
- `matching.py` — shared longest-prefix module matching (config + boundary check).
- Edge classes: `first_party_intra`, `first_party_cross`, `stdlib`,
  `third_party`, `unknown`.
- The dist↔import bridge is **only** `importlib.metadata.packages_distributions()`.
  Never guess `import_name == dist.replace('-', '_')` (wrong for PyYAML→yaml,
  scikit-learn→sklearn, beautifulsoup4→bs4). Normalise dist names per PEP 503.

## Tooling

- **uv** for everything: `uv sync`, `uv run <tool>`, `uv build`.
- **ruff** for lint + format: `uv run ruff check` / `uv run ruff format`.
- **ty** (Astral, preview) for type-checking: `uv run ty check`. Full type hints;
  treat the engine as strict-typed.
- **pytest** (+ pytest-benchmark) for tests: `uv run pytest`.
- **Zensical** for docs (dev/docs only): `uv run zensical build` / `zensical`.
- Conventional Commits style messages; commit per phase.

## Testing

Fixture mini-projects under `tests/fixtures/` (NOT linted or type-checked — they
contain deliberate violations). The flagship fixture is a tiny **uv workspace**
with exactly four planted violations: a forbidden internal import, an undeclared
third-party import, an unused declared dep, and a cross-member leakage case.
Each check must catch **exactly** the intended violations and nothing else.

## Hard prerequisite to remember

`packages_distributions()` reflects the venv `curfew` runs in. In a uv workspace
that's the single shared venv (which is exactly what makes leak detection
possible), so curfew must be run **inside the workspace venv**.
