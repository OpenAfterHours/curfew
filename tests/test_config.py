from __future__ import annotations

from pathlib import Path

from curfew.config import load_config


def test_load_single_pkg(single_pkg: Path) -> None:
    config = load_config(single_pkg)
    assert len(config.members) == 1
    assert config.source_roots[0].name == "src"
    assert config.rules == ()


def test_load_workspace_rules(workspace: Path) -> None:
    config = load_config(workspace)
    assert len(config.rules) == 1
    rule = config.rules[0]
    assert rule.pattern.prefix == "acme_core.engine"
    assert rule.depends_on == ()


def test_curfew_toml_overrides_pyproject(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.0.0"\n\n'
        "[tool.curfew]\ndefault_deny = false\n\n"
        '[tool.curfew.modules."demo.a"]\ndepends_on = ["demo.b"]\n',
        encoding="utf-8",
    )
    (tmp_path / "src" / "demo").mkdir(parents=True)
    (tmp_path / "src" / "demo" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "curfew.toml").write_text(
        'default_deny = true\n\n[modules."demo.a"]\ndepends_on = ["demo.c"]\n',
        encoding="utf-8",
    )

    config = load_config(tmp_path)
    assert config.default_deny is True  # overridden by curfew.toml
    rule = config.rules[0]
    assert [p.prefix for p in rule.depends_on] == ["demo.c"]  # module entry overridden


def test_external_ignore_normalised(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.0.0"\n\n'
        '[tool.curfew.external]\nignore = ["Setup_Tools"]\n',
        encoding="utf-8",
    )
    (tmp_path / "src" / "demo").mkdir(parents=True)
    (tmp_path / "src" / "demo" / "__init__.py").write_text("", encoding="utf-8")

    config = load_config(tmp_path)
    assert config.ignore_external == frozenset({"setup-tools"})
