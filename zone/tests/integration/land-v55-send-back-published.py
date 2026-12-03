"""Send-back refuses, under the approvals lock, a commit already on base and a base read git cannot answer."""
import importlib
import json
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry(
    "cl_integration_send_back_published", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
_real_sent_back_record = cl.sent_back_record


@pytest.fixture
def unit(tmp_path, monkeypatch):
    root = tmp_path / "team"
    (root / "zwt" / "app").mkdir(parents=True)
    (root / "zwt" / "orc").mkdir()
    land = root / "land"
    land.mkdir()
    team = SimpleNamespace(v55=True, zones={"app": [], "orc": []}, root=root, dir=land,
                           repo=tmp_path / "repo", m={"base": "main"},
                           c=lambda key, default: default, notify=Mock())
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=land / "config"))
    monkeypatch.setattr(cl, "zone_squash", Mock(side_effect=lambda team, zone, cfg: "fullchange" if zone == "app" else None))
    monkeypatch.setattr(cl.codeteam_jj, "resolve_revision", Mock(return_value=("fullchange", "currentcommit")))
    return SimpleNamespace(team=team)


def args():
    return SimpleNamespace(change="X", commit="currentcommit", finding=[["a.py:3", "2", "boom"], ["b.py:4-6", "1", "x y"]])


def approval(team):
    path = team.dir / "approvals" / "oldapproval.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"commit_id": "oldapproval", "zone": "app"}))
    return path


def sent_back(team):
    path = team.dir / "sent-back" / "fullchange.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"change_id": "fullchange", "commit_id": "reviewedcommit"}))
    return path


def files(team):
    return {str(p.relative_to(team.dir)): p.read_bytes() for p in team.dir.rglob("*")
            if p.is_file() and p not in (team.dir / "lock", team.dir / "approvals.lock")}


@pytest.mark.parametrize("case", [
    pytest.param("published-during-wait", id="published-under-lock"),
    pytest.param("git-indeterminate", id="git-indeterminate"),
])
def test_send_back_refused_on_a_commit_on_base_or_a_base_read_git_cannot_answer(unit, monkeypatch, capsys, case):
    approval_path = approval(unit.team)
    path = sent_back(unit.team)
    path.write_text(json.dumps({"change_id": "fullchange", "commit_id": "reviewedcommit", "zone": "app", "findings": []}))
    before = files(unit.team)
    entered, inside, git_checks = False, False, []

    @contextmanager
    def recording_lock(_team):
        nonlocal entered, inside
        entered = inside = True
        try:
            yield
        finally:
            inside = False

    def git(repo, *command, **kwargs):
        assert repo == unit.team.repo
        assert command == ("merge-base", "--is-ancestor", "currentcommit", "refs/heads/main")
        git_checks.append(inside)
        return SimpleNamespace(returncode=128 if case == "git-indeterminate" else 0 if entered else 1,
                               stdout="", stderr="")

    monkeypatch.setattr(cl, "approvals_lock", recording_lock)
    monkeypatch.setattr(cl, "git", git)
    monkeypatch.setattr(cl, "sent_back_record", _real_sent_back_record)
    code = 0
    try:
        cl.cmd_send_back(unit.team, args())
    except SystemExit as exc:
        code = exc.code
    if case == "git-indeterminate":
        assert code == 1
        error = capsys.readouterr().err
        assert "currentcommit" in error and "128" in error
        assert approval_path.exists()
    else:
        assert code == 5
        assert "published" in capsys.readouterr().err.lower()
    assert git_checks == [True]
    assert files(unit.team) == before
    assert path.exists()
    unit.team.notify.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
