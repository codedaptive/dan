"""Command names in post-publish failures and refused-publish resets."""
import importlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

setup = importlib.import_module("land-v55-setup")

existing = setup.load_entry("comment_only", Path(__file__).with_name("land-v55-comment-only.py"), run=None)
cl = existing.cl
world = existing.world


@pytest.fixture(autouse=True)
def no_squash_wos(monkeypatch):
    # The fake jj knows no evolog; these tests compare stderr exactly.
    monkeypatch.setattr(cl, "squash_wos", Mock(return_value=None))


def waiting_landing(world):
    world.jj.bookmarks["integration"] = "M1"
    rec = {"change_id": "fullchange", "commit": "S", "zone": "app",
           "position": "M1", "base": "E", "changed": []}
    (world.team.dir / cl.LANDING_FILE).write_text(json.dumps(rec))


def test_land_change_move_failure_names_land_change(world, capsys, monkeypatch):
    monkeypatch.setattr(cl, "comment_only_squash", Mock(return_value=True))
    monkeypatch.setattr(cl, "move_zones_onto", Mock(side_effect=ValueError("move broke")))
    with pytest.raises(SystemExit) as exc:
        cl.cmd_land_change(world.team, SimpleNamespace(change="fullchange"))
    assert exc.value.code == 1
    assert capsys.readouterr().err == (
        "land-change fullchange: moves after the publish failed: move broke; "
        "every zone with a folder is retried at the next queue-run pass that gets past its checks, and a failed zone with no folder stays listed until its folder returns\n")


def test_land_verdict_move_failure_names_land_verdict(world, capsys, monkeypatch):
    waiting_landing(world)
    monkeypatch.setattr(cl, "move_zones_onto", Mock(side_effect=ValueError("move broke")))
    with pytest.raises(SystemExit) as exc:
        cl.cmd_land_verdict(world.team, SimpleNamespace(change="fullchange", verdict="pass", failure=[]))
    assert exc.value.code == 1
    assert capsys.readouterr().err == (
        "land-verdict fullchange: moves after the publish failed: move broke; "
        "every zone with a folder is retried at the next queue-run pass that gets past its checks, and a failed zone with no folder stays listed until its folder returns\n")


def test_land_change_refused_publish_records_land_change(world, monkeypatch):
    monkeypatch.setattr(cl, "comment_only_squash", Mock(return_value=True))
    publish = cl.codeteam_jj.publish

    def moved_base(*args, **kwargs):
        world.jj.bookmarks["main"] = "O"
        return publish(*args, **kwargs)

    with patch.object(cl.codeteam_jj, "publish", side_effect=moved_base):
        with pytest.raises(SystemExit) as exc:
            cl.cmd_land_change(world.team, SimpleNamespace(change="fullchange"))
    assert exc.value.code == 3
    assert json.loads((world.team.dir / cl.POSITIONS_FILE).read_text())["by"] == "land-change"


def test_land_verdict_refused_publish_records_land_verdict(world):
    waiting_landing(world)
    world.jj.bookmarks["main"] = "O"
    with pytest.raises(SystemExit) as exc:
        cl.cmd_land_verdict(world.team, SimpleNamespace(change="fullchange", verdict="pass", failure=[]))
    assert exc.value.code == 3
    assert json.loads((world.team.dir / cl.POSITIONS_FILE).read_text())["by"] == "land-verdict"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
