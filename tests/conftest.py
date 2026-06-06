from __future__ import annotations

from pathlib import Path

import pytest

# A fake import-name -> distribution map so tests never depend on what happens to
# be installed in the environment. Mirrors the real packages_distributions() shape.
FAKE_IMPORT_MAP: dict[str, tuple[str, ...]] = {
    "yaml": ("pyyaml",),
    "requests": ("requests",),
    "bs4": ("beautifulsoup4",),
    "click": ("click",),
    "google": ("google-api-core", "google-cloud-storage"),  # multi-dist import name
}


@pytest.fixture
def fixtures_dir() -> Path:
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def single_pkg(fixtures_dir: Path) -> Path:
    return fixtures_dir / "single_pkg"


@pytest.fixture
def workspace(fixtures_dir: Path) -> Path:
    return fixtures_dir / "workspace"


@pytest.fixture
def import_map() -> dict[str, tuple[str, ...]]:
    return dict(FAKE_IMPORT_MAP)
