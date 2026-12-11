"""Concurrent move records and published marks follow completed moves."""
import importlib
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_move_record_writers", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
git_out = setup.git_out


@pytest.fixture
def team_and_moves(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    git_out(repo, "init", "-q", "-b", "main")
    git_out(repo, "commit", "--allow-empty", "-qm", "base")
    base = git_out(repo, "rev-parse", "HEAD")
    for zone in ("a", "shared", "zonetool"):
        git_out(repo, "branch", f"zone/{zone}", base)
    git_out(repo, "commit", "--allow-empty", "-qm", "shared landed")
    landed = git_out(repo, "rev-parse", "HEAD")
    git_out(repo, "commit", "--allow-empty", "-qm", "main advances")
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=repo, m={},
                           c=lambda key, default: default, notify=Mock())
    moves = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "move_zones", moves)
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", Mock(return_value=None))
    (team.dir / cl.MOVES_FILE).write_text(json.dumps({"shared": cl.PUBLISHED_MARK + "later"}))
    return team, moves, base, landed


@pytest.mark.parametrize("check", [
    pytest.param("record", id="stale-mark-not-written-back"),
    pytest.param("later-call", id="not-named-again"),
])
def test_concurrent_move_writers(team_and_moves, check):
    team, moves, _, _ = team_and_moves
    record = team.dir / cl.MOVES_FILE
    landing = team.dir / cl.LANDING_FILE
    landing.write_text(json.dumps({"change_id": "held", "commit": "held", "zone": "shared"}))
    entered = False

    def move(repo, base, folders, **kwargs):
        nonlocal entered
        if kwargs["published"] == "zone/a" and not entered:
            entered = True
            landing.unlink()
            cl.move_zones_onto(team, "main", ["shared"], published="shared")
            current = json.loads(record.read_text()) if record.exists() else {}
            assert "shared" not in current
        return {key: cl.codeteam_jj.ZoneMove("moved", {}, None, None, None) for key in folders}

    moves.side_effect = move
    cl.move_zones_onto(team, "main", ["a", "shared"], published="a")
    if check == "record":
        current = json.loads(record.read_text()) if record.exists() else {}
        assert "shared" not in current
    else:
        moves.reset_mock()
        cl.move_zones_onto(team, "main", ["a", "shared"], published="zonetool")
        assert "zone/shared" not in [call.kwargs["published"] for call in moves.call_args_list]


@pytest.mark.parametrize("contains_landed, expected", [
    pytest.param(True, {"zone/zonetool": {"zone/shared", "zone/zonetool"}}, id="holds-landed"),
    pytest.param(False, {"zone/shared": {"zone/shared"}, "zone/zonetool": {"zone/zonetool"}},
                 id="lacks-landed"),
])
def test_published_mark_with_landed_history(team_and_moves, contains_landed, expected):
    team, moves, base, landed = team_and_moves
    if contains_landed:
        git_out(team.repo, "update-ref", "refs/heads/zone/shared", landed)
    (team.dir / cl.PUBLISHED_FILE).write_text(json.dumps({
        "time": "2026-12-11T00:00:00Z", "commit": base, "change_id": "x",
        "zone": "shared", "landed": landed,
    }) + "\n")
    moves.side_effect = lambda repo, base, folders, **kwargs: {
        key: cl.codeteam_jj.ZoneMove("moved", {}, None, None, None) for key in folders
    }

    cl.move_zones_onto(team, "main", ["shared", "zonetool"], published="zonetool")

    calls = {call.kwargs["published"]: set(call.args[2]) for call in moves.call_args_list}
    assert calls == expected
