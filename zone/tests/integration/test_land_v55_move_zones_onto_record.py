"""Failed zone moves remain visible; a failure is reported unless the record already holds it."""
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_move_zones_test", str(ROOT / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)
ZoneMove = cl.codeteam_jj.ZoneMove


@pytest.fixture
def setup(tmp_path, monkeypatch):
    (tmp_path / "zwt/a").mkdir(parents=True)
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=tmp_path / "repo", notify=Mock(), c=lambda key, default: default)
    jj = SimpleNamespace(squash_out=Mock(return_value="change"), move_zones=Mock())
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "approved_commit", Mock(return_value="approved"))
    return team, jj


def test_failed_zone_stays_in_moves_record(setup):
    team, jj = setup
    jj.move_zones.return_value = {"zone/a": ZoneMove("failed", {}, None, None, "divergent squash: two commits")}
    cl.move_zones_onto(team, "main", ["a"], team.dir / "jj.toml")
    path = team.dir / "v55-moves.json"
    assert path.is_file(), "failed zone must remain listed for retry"
    assert json.loads(path.read_text()) == {"a": "failed: divergent squash: two commits"}


def test_same_failure_notifies_and_prints_once(setup, capsys):
    team, jj = setup
    jj.move_zones.return_value = {"zone/a": ZoneMove("failed", {}, None, None, "divergent squash: two commits")}
    for _ in range(2):
        cl.move_zones_onto(team, "main", ["a"], team.dir / "jj.toml")
    assert team.notify.call_args_list == [call("orc", "NOTE", "move of zone/a failed: divergent squash: two commits")]
    assert capsys.readouterr().out.splitlines() == ["zone/a: failed: divergent squash: two commits"]


def test_changed_failure_sends_second_note_and_prints(setup, capsys):
    team, jj = setup
    jj.move_zones.side_effect = [
        {"zone/a": ZoneMove("failed", {}, None, None, "divergent squash: two commits")},
        {"zone/a": ZoneMove("failed", {}, None, None, "jj rebase exited 1: boom")},
    ]
    for _ in range(2):
        cl.move_zones_onto(team, "main", ["a"], team.dir / "jj.toml")
    assert team.notify.call_args_list == [
        call("orc", "NOTE", "move of zone/a failed: divergent squash: two commits"),
        call("orc", "NOTE", "move of zone/a failed: jj rebase exited 1: boom"),
    ]
    assert capsys.readouterr().out.splitlines() == [
        "zone/a: failed: divergent squash: two commits", "zone/a: failed: jj rebase exited 1: boom",
    ]
    path = team.dir / "v55-moves.json"
    assert path.is_file(), "latest failure must remain listed for retry"
    assert json.loads(path.read_text()) == {"a": "failed: jj rebase exited 1: boom"}


def test_same_failure_after_put_off_pass_is_sent_again(setup, capsys):
    team, jj = setup
    jj.move_zones.side_effect = [
        {"zone/a": ZoneMove("failed", {}, None, None, "divergent squash: two commits")},
        {"zone/a": ZoneMove("later", {}, None, None, None)},
        {"zone/a": ZoneMove("failed", {}, None, None, "divergent squash: two commits")},
    ]
    path = team.dir / "v55-moves.json"
    cl.move_zones_onto(team, "main", ["a"], team.dir / "jj.toml")
    cl.move_zones_onto(team, "main", ["a"], team.dir / "jj.toml")
    assert json.loads(path.read_text()) == {"a": "later"}
    cl.move_zones_onto(team, "main", ["a"], team.dir / "jj.toml")
    assert team.notify.call_args_list == [call("orc", "NOTE", "move of zone/a failed: divergent squash: two commits")] * 2
    assert capsys.readouterr().out.splitlines() == [
        "zone/a: failed: divergent squash: two commits", "zone/a: later, moved at a later pass",
        "zone/a: failed: divergent squash: two commits",
    ]
    assert json.loads(path.read_text()) == {"a": "failed: divergent squash: two commits"}


@pytest.mark.parametrize("failure", ["failed: boom", "failed-after-publish"])
def test_missing_failed_zone_remains_without_repeated_report(setup, capsys, failure):
    team, jj = setup
    path = team.dir / "v55-moves.json"
    path.write_text(json.dumps({"b": failure}))
    jj.move_zones.return_value = {}

    cl.move_zones_onto(team, "main", ["b"], team.dir / "jj.toml")

    team.notify.assert_not_called()
    assert capsys.readouterr().out == ""
    assert path.is_file(), "missing failed zone must remain listed for retry"
    assert json.loads(path.read_text()) == {"b": failure}


def test_missing_failed_zone_remains_when_another_moves(setup, monkeypatch):
    team, jj = setup
    path = team.dir / "v55-moves.json"
    path.write_text(json.dumps({"a": "later", "b": "failed: boom"}))
    jj.move_zones.return_value = {"zone/a": ZoneMove("moved", {}, None, None, None)}
    monkeypatch.setattr(cl, "report_moved_zone", Mock())

    cl.move_zones_onto(team, "main", ["a", "b"], team.dir / "jj.toml")

    assert path.is_file(), "missing failed zone must remain after another zone moves"
    assert json.loads(path.read_text()) == {"b": "failed: boom"}


def test_missing_put_off_zone_is_dropped(setup):
    team, jj = setup
    path = team.dir / "v55-moves.json"
    path.write_text(json.dumps({"b": "later"}))
    jj.move_zones.return_value = {}

    cl.move_zones_onto(team, "main", ["b"], team.dir / "jj.toml")

    assert not path.exists()


def test_non_object_record_is_replaced_and_failure_notified(setup):
    team, jj = setup
    path = team.dir / "v55-moves.json"
    path.write_text('["a"]')
    jj.move_zones.return_value = {"zone/a": ZoneMove("failed", {}, None, None, "boom")}

    cl.move_zones_onto(team, "main", ["a"], team.dir / "jj.toml")

    assert json.loads(path.read_text()) == {"a": "failed: boom"}
    team.notify.assert_called_once_with("orc", "NOTE", "move of zone/a failed: boom")


def test_folder_appears_after_snapshot_keeps_failure_without_note(setup, monkeypatch):
    team, jj = setup
    path = team.dir / "v55-moves.json"
    path.write_text(json.dumps({"b": "failed: boom"}))
    jj.move_zones.return_value = {}
    target = team.root / "zwt/b"
    real_is_dir = Path.is_dir
    seen = []

    def is_dir(folder):
        if folder == target:
            seen.append(folder)
            return len(seen) > 1
        return real_is_dir(folder)

    monkeypatch.setattr(Path, "is_dir", is_dir)
    cl.move_zones_onto(team, "main", ["b"], team.dir / "jj.toml")

    assert json.loads(path.read_text()) == {"b": "failed: boom"}
    jj.move_zones.assert_called_once_with(team.repo, "main", {}, config=team.dir / "jj.toml", approved={})
    team.notify.assert_not_called()
    assert len(seen) == 1


def test_folder_vanishes_after_snapshot_move_result_decides_record(setup, monkeypatch):
    team, jj = setup
    path = team.dir / "v55-moves.json"
    path.write_text(json.dumps({"b": "failed: boom"}))
    target = team.root / "zwt/b"
    jj.move_zones.return_value = {"zone/b": ZoneMove("later", {}, None, None, None)}
    real_is_dir = Path.is_dir
    seen = []

    def is_dir(folder):
        if folder == target:
            seen.append(folder)
            return len(seen) == 1
        return real_is_dir(folder)

    monkeypatch.setattr(Path, "is_dir", is_dir)
    cl.move_zones_onto(team, "main", ["b"], team.dir / "jj.toml")

    jj.move_zones.assert_called_once_with(team.repo, "main", {"zone/b": target},
                                          config=team.dir / "jj.toml", approved={"zone/b": "approved"})
    assert json.loads(path.read_text()) == {"b": "later"}
    assert len(seen) == 1


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
