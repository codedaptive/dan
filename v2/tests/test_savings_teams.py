import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.savings_teams import savings_teams
from conftest import integration_module  # noqa: E402


@integration_module
@pytest.mark.parametrize("failure", [ValueError("bad manifest"), SystemExit(1)])
def test_manifest_order_reuses_loaded_rows_loads_missing_and_skips_failures(tmp_path, failure):
    first = tmp_path / "a.toml"
    loaded = tmp_path / "b.toml"
    broken = tmp_path / "c.toml"
    last = tmp_path / "d.toml"
    row = {"name": "already", "root": "/loaded", "manifest": str(loaded), "extra": "preserved"}
    calls = []

    def load_v1(path):
        calls.append(path)
        if path == broken:
            raise failure
        if path == first:
            return SimpleNamespace(product="first", root=Path("/first"))
        if path == last:
            return SimpleNamespace(product="last", root=Path("/last"))
        raise AssertionError("loaded row must be reused")

    assert savings_teams([first, loaded, broken, last], [row], load_v1) == [
        {"name": "first", "root": "/first", "manifest": str(first)},
        {"name": "already", "root": "/loaded", "manifest": str(loaded), "extra": "preserved"},
        {"name": "last", "root": "/last", "manifest": str(last)},
    ]
    assert calls == [first, broken, last]
