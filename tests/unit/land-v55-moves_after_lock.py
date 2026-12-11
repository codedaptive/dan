"""Zone moves queued under the landing lock run after the block, with the block's exit first."""
import importlib
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_moves_after_lock", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("block_exit, failing, move_error, expected", [
    (None, set(), ValueError, None),
    (None, {"app"}, ValueError, 1),
    (3, {"app"}, ValueError, 3),
    (3, set(), ValueError, 3),
    (None, {"app"}, RuntimeError, RuntimeError),
], ids=["moves-ok", "first-move-fails", "block-exit-wins", "block-exit-alone", "first-move-raises"])
def test_moves_after_lock(tmp_path, monkeypatch, block_exit, failing, move_error, expected):
    moved = []

    def move(team, base, zones, published=None):
        moved.append(published)
        if published in failing:
            raise move_error("boom")

    monkeypatch.setattr(cl, "move_zones_onto", Mock(side_effect=move))
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["app", "web"])
    monkeypatch.setattr(cl, "zone_branch_exists", lambda team, zone: False)
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, m={"base": "main"})

    def block():
        with cl.moves_after_lock(team):
            team.zone_moves_after_lock.append(("app", "A", "land-verdict"))
            team.zone_moves_after_lock.append(("web", "B", "land-verdict"))
            assert moved == []
            if block_exit is not None:
                cl.sys.exit(block_exit)

    if expected is None:
        block()
    else:
        with pytest.raises(RuntimeError if expected is RuntimeError else SystemExit) as exc:
            block()
        if expected is not RuntimeError:
            assert exc.value.code == expected
    assert moved == ["app", "web"]
    assert not hasattr(team, "zone_moves_after_lock")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
