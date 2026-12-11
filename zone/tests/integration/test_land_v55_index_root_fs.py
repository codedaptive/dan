"""Index root selection against real directories and links."""
import importlib
import os
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.fixture
def land(tmp_path, monkeypatch):
    return setup.land_module(monkeypatch, tmp_path, "index_root_codeteam_land")


@pytest.mark.parametrize("broken", [False, True], ids=["symlink", "broken-symlink"])
def test_symlinked_index_selects_folder(land, tmp_path, broken):
    target = tmp_path / ("missing" if broken else "target")
    if not broken:
        target.mkdir()
    (tmp_path / ".codegraph").symlink_to(target, target_is_directory=True)
    team = SimpleNamespace(repo=tmp_path / "repo") if broken else None
    assert land.index_root(team, tmp_path) == tmp_path
