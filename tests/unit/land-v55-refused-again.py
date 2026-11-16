"""A refused publish, then origin moves again before accept-positions: the next land-change lands on that origin."""
import contextlib
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_refused", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


class FakeJj:
    def __init__(self):
        self.bookmarks = {"main": "O", "integration": "M1"}
        self.parents = {"E": (), "O": ("E",), "S": ("E",), "M1": ("E", "S")}
        self.counter = 1
        self.calls = []

    def resolve(self, rev):
        return self.bookmarks.get(rev, {"fullchange": "S"}.get(rev, rev))

    def ancestor(self, ancestor, commit):
        if ancestor == commit:
            return True
        return any(self.ancestor(ancestor, parent) for parent in self.parents.get(commit, ()))

    def run(self, argv, **kwargs):
        args = argv[3:]
        self.calls.append(args)
        out, err, code = "", "", 0
        if args == ["--version"]:
            out = "jj 0.47.1\n"
        elif args[:3] == ["log", "--no-graph", "-r"]:
            rev, template = args[3], args[5]
            if " & merges() ~ ::" in rev:
                commit = self.resolve(rev.split(" & ")[0])
                origin = self.resolve(rev.split("::")[1])
                if len(self.parents.get(commit, ())) > 1 and not self.ancestor(commit, origin):
                    out = commit + "\n"
            elif template.startswith('if(conflict'):
                out = "clean\n"
            elif template.startswith('change_id ++ " "'):
                out = "fullchange S\n"
            else:
                out = self.resolve(rev) + "\n"
        elif args[:2] == ["bookmark", "set"]:
            self.bookmarks[args[2]] = self.resolve(args[args.index("-r") + 1])
        elif args[:2] == ["bookmark", "move"]:
            bookmark = args[2]
            target = self.resolve(args[args.index("--to") + 1])
            old = self.bookmarks[bookmark]
            if "--from" in args and self.resolve(args[args.index("--from") + 1]) != old:
                pass
            elif not self.ancestor(old, target):
                code, err = 1, "Refusing to move bookmark backwards or sideways\n"
            else:
                self.bookmarks[bookmark] = target
        elif args[0] == "new" and "--no-edit" in args:
            self.counter += 1
            commit = f"M{self.counter}"
            self.parents[commit] = (self.resolve(args[1]), self.resolve(args[2]))
            err = f"Created new commit {commit} merge\n"
        elif args[0] in ("new", "abandon"):
            pass
        else:
            raise AssertionError(f"unexpected jj command: {args!r}")
        return SimpleNamespace(returncode=code, stdout=out, stderr=err)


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


def test_ancestor_integration_moves_and_records_returned_position(world, monkeypatch, capsys):
    world.jj.parents["O2"] = ("O",)
    path = world.team.dir / cl.POSITIONS_FILE
    path.write_text(json.dumps({"refs": {"refs/heads/main": "O2", "refs/heads/integration": "O"}}))
    reset = Mock(return_value="reset-position")
    monkeypatch.setattr(cl.codeteam_jj, "reset_integration", reset)
    cl.integration_onto_base(world.team, world.folder, world.cfg)
    reset.assert_called_once_with(world.folder, "integration", "O2", config=world.cfg)
    record = json.loads(path.read_text())
    assert record["refs"] == {"refs/heads/main": "O2", "refs/heads/integration": "reset-position"}
    assert record["by"] == "land-change"
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 1
    assert "O2" in lines[0]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
