"""Refused publication, the position guard, and a fresh landing on the moved base."""
import contextlib
import importlib
import json
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_refused")


class FakeJj:
    def __init__(self):
        self.bookmarks = {"main": "O", "integration": "M1"}
        self.parents = {"E": (), "O": ("E",), "S": ("E",), "M1": ("E", "S")}
        self.counter = 1

    def resolve(self, rev):
        return self.bookmarks.get(rev, {"fullchange": "S"}.get(rev, rev))

    def ancestor(self, ancestor, commit):
        if ancestor == commit:
            return True
        return any(self.ancestor(ancestor, parent) for parent in self.parents.get(commit, ()))

    def run(self, argv, **kwargs):
        args = argv[3:]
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
    monkeypatch.setattr(cl.codeteam_jj, "subprocess", SimpleNamespace(run=jj.run, DEVNULL=subprocess.DEVNULL))
    monkeypatch.setattr(cl, "git", lambda repo, *args, **kwargs: SimpleNamespace(
        returncode=0, stderr="", stdout=jj.resolve(args[1].removeprefix("refs/heads/")) + "\n"
        if args[0] == "rev-parse" else ""))
    monkeypatch.setattr(cl, "Lock", lambda team: contextlib.nullcontext())
    monkeypatch.setattr(cl, "jj_config", lambda team: cfg)
    monkeypatch.setattr(cl, "integration_folder", lambda team, cfg: folder)
    monkeypatch.setattr(cl, "current_positions", lambda team: {
        "refs/heads/main": jj.bookmarks["main"], "refs/heads/integration": jj.bookmarks["integration"]})
    monkeypatch.setattr(cl, "zone_squash", lambda team, zone, cfg: "fullchange")
    monkeypatch.setattr(cl, "check_landing_approval", Mock())
    monkeypatch.setattr(cl, "landing_list", lambda *args: [])
    monkeypatch.setattr(cl, "comment_only_squash", Mock(return_value=False))
    monkeypatch.setattr(cl, "move_zones_onto", Mock())
    monkeypatch.setattr(cl, "move_live_checkout", Mock())
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", lambda *args, **kwargs: contextlib.nullcontext())
    monkeypatch.setattr(cl, "add_evidence", Mock())
    (land / cl.POSITIONS_FILE).write_text(json.dumps({"refs": {"refs/heads/main": "E", "refs/heads/integration": "M1"}}))
    (land / cl.LANDING_FILE).write_text(json.dumps({"change_id": "fullchange", "commit": "S", "zone": "app",
                                                   "position": "M1", "base": "E", "changed": []}))
    return SimpleNamespace(team=team, jj=jj)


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


def test_refused_publish_resets_to_moved_origin(world, capsys):
    assert verdict(world, "pass") == 3
    assert world.jj.bookmarks["integration"] == "O"
    refs = json.loads((world.team.dir / cl.POSITIONS_FILE).read_text())["refs"]
    assert refs == {"refs/heads/main": "E", "refs/heads/integration": "O"}
    assert not (world.team.dir / cl.LANDING_FILE).exists()
    stderr = capsys.readouterr().err
    assert "integration reset to O" in stderr
    assert "land it again from G6" in stderr


def test_guard_then_accepted_landing_merges_on_moved_origin(world):
    verdict(world, "pass")
    assert land_change(world) == 5
    accept(world)
    assert land_change(world) == 0
    merge = world.jj.bookmarks["integration"]
    assert "O" in world.jj.parents[merge]
    assert json.loads((world.team.dir / cl.LANDING_FILE).read_text())["base"] == "O"


def test_second_verdict_publishes_forward_from_moved_origin(world):
    verdict(world, "pass")
    accept(world)
    land_change(world)
    assert verdict(world, "pass") == 0
    assert world.jj.bookmarks["main"] == world.jj.bookmarks["integration"]
    assert world.jj.ancestor("O", world.jj.bookmarks["main"])
    assert world.jj.bookmarks["main"] != "O"


def test_failed_verdict_resets_to_landing_base(world, monkeypatch):
    monkeypatch.setattr(cl, "squash_hunks", Mock(return_value={"a.py": [(1, 1)]}), raising=False)
    landing = world.team.dir / cl.LANDING_FILE
    landing.write_text(json.dumps({**json.loads(landing.read_text()), "g7_failures": ["a.py:1 bad"]}))
    assert verdict(world, "fail") == 0
    assert world.jj.bookmarks["integration"] == "E"
    assert not (world.team.dir / cl.LANDING_FILE).exists()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
