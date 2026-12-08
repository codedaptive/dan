"""A refused publish, then origin moves again before accept-positions: the next land-change lands on that origin.
The fake jj is tests/unit/land-v55-refused-publish.py's."""
import contextlib
import importlib
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_refused")


class FakeJj(setup.load_entry("refused_publish", Path(__file__).with_name("land-v55-refused-publish.py"),
                              run=None).FakeJj):
    """land-v55-refused-publish.py's jj, recording each command's arguments in calls."""

    def __init__(self):
        super().__init__()
        self.calls = []

    def run(self, argv, **kwargs):
        self.calls.append(argv[3:])
        return super().run(argv, **kwargs)


@pytest.fixture
def world(tmp_path, monkeypatch):
    root = tmp_path / "team"
    folder = root / "jj-integration"
    folder.mkdir(parents=True)
    (root / "zwt" / "app").mkdir(parents=True)
    land = root / "land"
    land.mkdir()
    cfg = land / "jj-config.toml"
    cfg.write_text("")
    team = SimpleNamespace(v55=True, zones={"app": []}, m={"base": "main"}, integration="integration",
                           c=lambda key, default: default, notify=Mock(), repo=tmp_path, root=root, dir=land,
                           manifest=tmp_path / "team.toml", cfg={})
    jj = FakeJj()

    def fake_git(repo, *args, **kwargs):
        code = 0
        if args[:2] == ("merge-base", "--is-ancestor"):
            code = 0 if jj.ancestor(args[2], args[3]) else 1
        return SimpleNamespace(returncode=code, stdout="", stderr="")

    monkeypatch.setattr(cl, "git", fake_git)
    monkeypatch.setattr(cl.codeteam_jj, "subprocess", SimpleNamespace(run=jj.run, DEVNULL=subprocess.DEVNULL))
    monkeypatch.setattr(cl, "Lock", lambda team: contextlib.nullcontext())
    monkeypatch.setattr(cl, "jj_config", lambda team: cfg)
    monkeypatch.setattr(cl, "integration_folder", lambda team, cfg: folder)
    monkeypatch.setattr(cl, "current_positions", lambda team: {
        "refs/heads/main": jj.bookmarks["main"], "refs/heads/integration": jj.bookmarks["integration"]})
    monkeypatch.setattr(cl, "zone_squash", lambda team, zone, cfg: "fullchange")
    monkeypatch.setattr(cl, "check_landing_approval", Mock())
    monkeypatch.setattr(cl, "landing_list", lambda *args: [])
    monkeypatch.setattr(cl, "g7_commands", Mock(return_value=[]), raising=False)
    monkeypatch.setattr(cl, "move_zones_onto", Mock())
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", lambda *args, **kwargs: contextlib.nullcontext())
    # The fake's word IDs are no real commit IDs, which current_commit refuses: each commit is its change's current one.
    monkeypatch.setattr(cl.codeteam_jj, "current_commit", lambda tree, commit, **kwargs: ("change", commit))
    (land / cl.POSITIONS_FILE).write_text(json.dumps({"refs": {"refs/heads/main": "E", "refs/heads/integration": "M1"}}))
    (land / cl.LANDING_FILE).write_text(json.dumps({"change_id": "fullchange", "commit": "S", "zone": "app",
                                                   "position": "M1", "base": "E", "changed": []}))
    return SimpleNamespace(team=team, jj=jj, folder=folder, cfg=cfg)


def verdict(world, result):
    try:
        cl.cmd_land_verdict(world.team, SimpleNamespace(change="fullchange", verdict=result, failure=["a.py:1 bad"]))
    except SystemExit as exc:
        return exc.code
    return 0


def land_change(world):
    try:
        cl.cmd_land_change(world.team, SimpleNamespace(change="fullchange"))
    except SystemExit as exc:
        return exc.code
    return 0


def accept(world):
    cl.cmd_accept_positions(world.team, SimpleNamespace())


def test_refused_publish_then_origin_moves_again(world):
    assert verdict(world, "pass") == 3
    assert world.jj.bookmarks["integration"] == "O"
    world.jj.parents["O2"] = ("O",)
    world.jj.bookmarks["main"] = "O2"
    accept(world)
    assert land_change(world) == 0
    merge = world.jj.bookmarks["integration"]
    assert "O2" in world.jj.parents[merge]
    assert json.loads((world.team.dir / cl.POSITIONS_FILE).read_text())["refs"]["refs/heads/integration"] == merge
    assert json.loads((world.team.dir / cl.LANDING_FILE).read_text())["base"] == "O2"
    assert verdict(world, "pass") == 0
    assert world.jj.bookmarks["main"] == world.jj.bookmarks["integration"]
    assert world.jj.ancestor("O2", world.jj.bookmarks["main"])
    assert world.jj.bookmarks["main"] != "O2"


def test_conflicted_landing_after_origin_moves_keeps_integration_on_origin(world, monkeypatch):
    assert verdict(world, "pass") == 3
    world.jj.parents["O2"] = ("O",)
    world.jj.bookmarks["main"] = "O2"
    accept(world)
    land =Mock(return_value=cl.codeteam_jj.Landing(False, None, ("a.py",), ()))
    monkeypatch.setattr(cl.codeteam_jj, "land", land)
    assert land_change(world) == 2  # SPEC v5.5: a conflicted landing exits 2
    assert world.jj.bookmarks["integration"] == "O2"
    positions = json.loads((world.team.dir / cl.POSITIONS_FILE).read_text())
    assert positions["refs"] == {"refs/heads/main": "O2", "refs/heads/integration": "O2"}
    assert not (world.team.dir / cl.LANDING_FILE).exists()
    land.assert_called_once()


def test_equal_positions_land_without_reset_or_extra_output(world, capsys):
    assert verdict(world, "pass") == 3
    accept(world)
    capsys.readouterr()
    world.jj.calls.clear()
    assert land_change(world) == 0
    merge_call = next(i for i, args in enumerate(world.jj.calls) if args[0] == "new" and "--no-edit" in args)
    assert not any(args[:2] == ["bookmark", "set"] for args in world.jj.calls[:merge_call])
    assert capsys.readouterr().out == "landed fullchange on integration at M2\n"


@pytest.mark.parametrize("refs", [
    {"refs/heads/main": "O"},
    {"refs/heads/integration": "O"},
])
def test_missing_position_does_not_reset_or_write(world, monkeypatch, capsys, refs):
    path = world.team.dir / cl.POSITIONS_FILE
    path.write_text(json.dumps({"refs": refs}))
    before = path.read_text()
    reset = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "reset_integration", reset)
    # A git that calls everything an ancestor: only the missing position keeps the reset away.
    git = Mock(return_value=SimpleNamespace(returncode=0, stdout="", stderr=""))
    monkeypatch.setattr(cl, "git", git)
    world.jj.calls.clear()
    cl.integration_onto_base(world.team, world.folder, world.cfg)
    reset.assert_not_called()
    git.assert_not_called()
    assert world.jj.calls == []
    assert path.read_text() == before
    assert capsys.readouterr().out == ""


def test_diverged_integration_does_not_reset_or_write(world, monkeypatch, capsys):
    world.jj.parents.update({"O2": ("O",), "X": ("O",)})
    path = world.team.dir / cl.POSITIONS_FILE
    path.write_text(json.dumps({"refs": {"refs/heads/main": "O2", "refs/heads/integration": "X"}}))
    before = path.read_text()
    reset = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "reset_integration", reset)
    cl.integration_onto_base(world.team, world.folder, world.cfg)
    reset.assert_not_called()
    assert path.read_text() == before
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("visible", [
    pytest.param("O2", id="base-current"),
    pytest.param("O3", id="base-hidden"),
])
def test_ancestor_integration_moves_and_records_returned_position(world, monkeypatch, capsys, visible):
    world.jj.parents["O2"] = ("O",)
    path = world.team.dir / cl.POSITIONS_FILE
    path.write_text(json.dumps({"refs": {"refs/heads/main": "O2", "refs/heads/integration": "O"}}))
    reset = Mock(return_value="reset-position")
    monkeypatch.setattr(cl.codeteam_jj, "reset_integration", reset)
    monkeypatch.setattr(cl.codeteam_jj, "history", lambda: "jj")
    monkeypatch.setattr(cl.codeteam_jj, "current_commit", Mock(return_value=("basechange", visible)))
    cl.integration_onto_base(world.team, world.folder, world.cfg)
    reset.assert_called_once_with(world.folder, "integration", visible, config=world.cfg)
    record = json.loads(path.read_text())
    assert record["refs"] == {"refs/heads/main": "O2", "refs/heads/integration": "reset-position"}
    assert record["by"] == "land-change"
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 1
    assert "at reset-position" in lines[0]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
