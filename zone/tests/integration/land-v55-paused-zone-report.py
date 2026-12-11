import importlib
from types import SimpleNamespace
from unittest.mock import Mock

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_paused_zone_report", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


def test_move_zones_onto_reports_paused_replay(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    setup.git_out(repo, "init", "-q", "-b", "main")
    setup.git_out(repo, "commit", "--allow-empty", "-qm", "base")
    setup.git_out(repo, "branch", "zone/web")
    setup.git_out(repo, "commit", "--allow-empty", "-qm", "advance main")
    folder = tmp_path / "zwt" / "web"
    folder.mkdir(parents=True)
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=repo, m={}, notify=Mock(),
                           c=lambda key, default: default)
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", Mock(return_value=None))
    monkeypatch.setattr(cl.codeteam_jj, "move_zones", Mock(return_value={
        "zone/web": cl.codeteam_jj.ZoneMove("conflicted", {}, None, None, None)}))
    monkeypatch.setattr(cl.codeteam_jj, "codeteam_ccwuji", lambda args, path, actor=None, **_: {
        "paused": {"commit": "p1", "onto": "o1", "files": ["a.py"]}
        if args == ["status"] and path == folder and actor is None else None})

    cl.move_zones_onto(team, "main", ["web"])

    team.notify.assert_called_once_with(
        "Coord-web", "REQUEST",
        "zone/web not moved: conflicts to resolve in p1: a.py; "
        f"its replay of p1 onto o1 is paused in {folder}; "
        "it moves onto main at the next pass once none is left")
