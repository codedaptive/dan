import importlib
import json
from types import SimpleNamespace
from unittest.mock import Mock, create_autospec

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_move_published_test", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
ZoneMove = cl.codeteam_jj.ZoneMove


def move_zones(repo, origin, folders, *, config, approved=None, run=None, try_lock=None, published=None,
               closed=None) -> dict:
    """The signature of shared's codeteam_jj.move_zones in the history-ccwuji set (share/codeteam_jj_move_zones.py at
    shared's 88f0917f); the fake below is autospecced on it, so a call with a keyword that library does not take
    fails."""


@pytest.fixture
def moves(tmp_path, monkeypatch):
    (tmp_path / "zwt/app").mkdir(parents=True)
    (tmp_path / "zwt/web").mkdir()
    (tmp_path / "wo").mkdir()
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=tmp_path / "repo", notify=Mock(),
                           c=lambda key, default: default)
    jj = SimpleNamespace(squash_out=Mock(return_value=None), move_zones=create_autospec(move_zones))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "widen_zone_folder", Mock())
    monkeypatch.setattr(cl, "fold_hint", Mock(return_value=None))  # a refused zone's tip is conflicted too: no fold
    return team, jj


@pytest.mark.parametrize("published,status,previous,record,notification,output", [
    ("app", "later", None, {"app": "published: later"}, None, "zone/app: not moved: its ZIT lock is held; it moves at a later pass\n"),
    ("app", "later", "published: later", {"app": "published: later"}, None, ""),
    ("app", "requests", None, {"app": "published: requests"}, None, "zone/app: not moved: a request folder sits on its work; it moves once that folder joins\n"),
    ("app", "requests", "published: requests", {"app": "published: requests"}, None, ""),
    ("app", "failed", None, {"app": "published: failed: boom"}, "NOTE", "zone/app: failed: boom\n"),
    ("app", "failed", "published: failed: boom", {"app": "published: failed: boom"}, None, ""),
    ("app", "conflicted", None, {"app": "published: conflicted"}, "REQUEST", "zone/app: not moved: conflicts to resolve\n"),
    ("app", "conflicted", "published: conflicted", {"app": "published: conflicted"}, None, ""),
    ("app", "moved", "published: later", {}, None, "zone/app: moved\n"),
    ("web", "later", None, {"app": "later"}, None, "zone/app: not moved: its ZIT lock is held; it moves at a later pass\n"),
    ("web", "later", "later", {"app": "later"}, None, ""),
    ("web", "requests", None, {"app": "requests"}, None, "zone/app: not moved: a request folder sits on its work; it moves once that folder joins\n"),
    ("web", "requests", "requests", {"app": "requests"}, None, ""),
    ("web", "failed", None, {"app": "failed: boom"}, "NOTE", "zone/app: failed: boom\n"),
    ("web", "conflicted", None, {"app": "conflicted"}, "REQUEST", "zone/app: not moved: conflicts to resolve\n"),
    ("web", "conflicted", "conflicted", {"app": "conflicted"}, None, ""),
    ("web", "moved-conflicts", None, {}, "REQUEST", "zone/app: moved, with conflicts\n"),
], ids=["published-later", "published-later-repeat", "published-requests", "published-requests-repeat", "published-failed", "published-failed-repeat",
        "published-conflict", "published-conflict-repeat", "published-moved", "other-later", "other-later-repeat",
        "other-requests", "other-requests-repeat", "other-failed", "other-conflict", "other-conflict-repeat", "moved-conflicts"])
def test_move_zones_onto(moves, capsys, published, status, previous, record, notification, output):
    team, jj = moves
    path = team.dir / "v55-moves.json"
    if previous:
        path.write_text(json.dumps({"app": previous}))
    if previous and status == "conflicted":  # a repeat pass: this set of conflicted commits was already sent
        (team.dir / "v55-fold-sent.json").write_text(json.dumps({"app": ["abc123"]}))
    conflicts = {"abc123": ("src/a.py", "src/b.py")} if status == "conflicted" else {"abc123": ("src/a.py",)} if status == "moved-conflicts" else {}
    jj.move_zones.return_value = {"zone/app": ZoneMove("moved" if status == "moved-conflicts" else status, conflicts, None, None, "boom" if status == "failed" else None)}

    cl.move_zones_onto(team, "main", ["app"], team.dir / "jj.toml", published=published)

    assert jj.move_zones.call_args.kwargs["published"] == f"zone/{published}"
    assert jj.move_zones.call_args.args[2] == {"zone/app": team.root / "zwt/app"}
    assert (json.loads(path.read_text()) if path.exists() else {}) == record
    if notification:
        team.notify.assert_called_once()
        recipient, kind, message = team.notify.call_args.args
        assert kind == notification
        assert recipient == ("Coord-app" if notification == "REQUEST" else "orc")
        if status == "conflicted":
            assert message == "zone/app not moved: conflicts to resolve in abc123: src/a.py, src/b.py; it moves onto main at the next pass once none is left"
        elif status == "moved-conflicts":
            assert message == "zone/app moved onto main, with conflicts in abc123: src/a.py"
        else:
            assert "zone/app" in message and "boom" in message
    else:
        team.notify.assert_not_called()
    assert capsys.readouterr().out == output


@pytest.mark.parametrize("status, record", [
    ("moved", {}),
    ("requests", {"app": "published: requests"}),
    ("failed", {"app": "published: failed: boom"}),
], ids=["moved", "requests", "failed"])
def test_move_previously_published_first(moves, status, record):
    team, jj = moves
    path = team.dir / "v55-moves.json"
    path.write_text('{"app":"published: requests"}')
    jj.move_zones.side_effect = [
        {"zone/app": ZoneMove(status, {}, None, None, "boom" if status == "failed" else None)},
        {"zone/web": ZoneMove("moved", {}, None, None, None)},
    ]

    cl.move_zones_onto(team, "main", ["app", "web"], team.dir / "jj.toml", published="web")

    assert len(jj.move_zones.call_args_list) == 2
    first, second = jj.move_zones.call_args_list
    assert first.args[2] == {"zone/app": team.root / "zwt/app"}
    assert first.kwargs["published"] == "zone/app"
    assert second.args[2] == {"zone/web": team.root / "zwt/web"}
    assert second.kwargs["published"] == "zone/web"
    assert (json.loads(path.read_text()) if path.exists() else {}) == record


@pytest.mark.parametrize("batch", [False, True], ids=["single", "batch"])
@pytest.mark.parametrize("published, value", [("web", "later"), ("app", "published: later")])
@pytest.mark.parametrize("repeat", [False, True], ids=["first", "repeat"])
def test_move_zones_onto_skips_landing_squash(moves, capsys, batch, published, value, repeat):
    team, jj = moves
    member = {"change_id": "C1", "zone": "app", "commit": "X"}
    (team.dir / cl.LANDING_FILE).write_text(json.dumps({"batch": [member]} if batch else member))
    path = team.dir / cl.MOVES_FILE
    if repeat:
        path.write_text(json.dumps({"app": value}))
    jj.move_zones.return_value = {"zone/web": ZoneMove("moved", {}, None, None, None)}

    cl.move_zones_onto(team, "main", ["app", "web"], team.dir / "jj.toml", published=published)

    assert [call.args[2] for call in jj.move_zones.call_args_list] == [{"zone/web": team.root / "zwt/web"}]
    assert (json.loads(path.read_text()) if path.exists() else {}) == {"app": value}
    line = "zone/app: not moved: a running landing holds its squash; it moves once that landing lets it go"
    assert capsys.readouterr().out.splitlines().count(line) == (0 if repeat else 1)
    team.notify.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
