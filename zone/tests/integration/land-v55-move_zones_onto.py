import importlib
import json
from types import SimpleNamespace
from unittest.mock import Mock, create_autospec

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_move_published_test", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
ZoneMove = cl.codeteam_jj.ZoneMove


def move_zones(repo, origin, folders, *, config, approved=None, run=None, try_lock=None, published=None,
               closed=None) -> dict:
    """The signature of shared's codeteam_jj.move_zones in the history-mr set (share/codeteam_jj_move_zones.py at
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
    return team, jj


@pytest.mark.parametrize("published,status,previous,record,notification", [
    ("app", "later", None, {"app": "published: later"}, None),
    ("app", "requests", None, {"app": "published: requests"}, None),
    ("app", "failed", None, {"app": "published: failed: boom"}, "NOTE"),
    ("app", "failed", "published: failed: boom", {"app": "published: failed: boom"}, None),
    ("app", "conflicted", None, {"app": "published: conflicted"}, "REQUEST"),
    ("app", "conflicted", "published: conflicted", {"app": "published: conflicted"}, None),
    ("app", "moved", "published: later", {}, None),
    ("web", "later", None, {"app": "later"}, None),
    ("web", "failed", None, {"app": "failed: boom"}, "NOTE"),
    ("web", "conflicted", None, {}, "REQUEST"),
], ids=["published-later", "published-requests", "published-failed", "published-failed-repeat",
        "published-conflict", "published-conflict-repeat", "published-moved", "other-later",
        "other-failed", "other-conflict"])
def test_move_zones_onto(moves, capsys, published, status, previous, record, notification):
    team, jj = moves
    path = team.dir / "v55-moves.json"
    if previous:
        path.write_text(json.dumps({"app": previous}))
    conflicts = {"abc123": ("src/a.py", "src/b.py")} if status == "conflicted" else {}
    jj.move_zones.return_value = {"zone/app": ZoneMove(status, conflicts, None, None, "boom" if status == "failed" else None)}

    cl.move_zones_onto(team, "main", ["app"], team.dir / "jj.toml", published=published)

    assert jj.move_zones.call_args.kwargs["published"] == f"zone/{published}"
    assert jj.move_zones.call_args.args[2] == {"zone/app": team.root / "zwt/app"}
    assert (json.loads(path.read_text()) if path.exists() else {}) == record
    if notification:
        team.notify.assert_called_once()
        recipient, kind, message = team.notify.call_args.args
        assert kind == notification
        assert recipient == ("Coord-app" if notification == "REQUEST" else "orc")
        if notification == "REQUEST":
            assert all(token in message for token in ("abc123", "src/a.py", "src/b.py"))
        else:
            assert "zone/app" in message and "boom" in message
    else:
        team.notify.assert_not_called()
    output = capsys.readouterr().out
    if status == "conflicted" and notification:
        assert "zone/app: conflicted" in output
    if status == "failed" and notification:
        assert "zone/app: failed: boom" in output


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


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
