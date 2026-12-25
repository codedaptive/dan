# codechi:test zit
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.approval.squash import cmd_squash
from dan.landing.approval.storage import approved_commit, save_approval
from dan.landing.moves.locks import approvals_lock
from dan.landing.folders.zit import cmd_zit
from dan.landing.land_files import SETS_FILE
from dan.landing.review.records import read_landing_rows
from dan.landing.shared.records import save_record
from test_landing_sets_held import make_held_set_case


@pytest.fixture
def lone_case(tmp_path, monkeypatch):
    ports, team, git, repo, app, _, _, _ = make_held_set_case(
        tmp_path, monkeypatch, "outside_set", Path(__file__).resolve().parents[3] / "bin"
    )
    team.m["heads_remote"] = "none"
    save_record(ports, team.dir / SETS_FILE, {})
    git(repo, "update-ref", "refs/heads/zone/app", git(app, "rev-parse", "HEAD"))
    tool = tmp_path / "external-bin"
    tool.mkdir()
    runner = tool / "zone-tool"
    runner.write_text('#!/bin/sh\nshift 9\nexec "$@"\n')
    runner.chmod(0o755)
    ports.here = tool
    team.m["lanes"][0]["test"] = "test -f app/file"
    ports.jin = SimpleNamespace(prove=lambda *args, **kwargs: {
        "exit": 0, "inventory": 1, "answered": 1, "ran": 0, "remaining": 0,
        "tests": [], "refusal": None, "findings": [], "feedback": [],
    })
    return ports, team, git, repo, app


@pytest.mark.parametrize("jin", [0, 2])
@pytest.mark.parametrize("case", ["unchanged", "moved-in-reach", "moved-outside-reach", "no-row"])
def test_squash_moved_tip(lone_case, capsys, jin, case):
    ports, team, git, repo, app = lone_case
    team.m["land"]["jin"] = jin
    tip = git(repo, "rev-parse", "zone/app")
    if case != "no-row":
        cmd_zit(ports, team, SimpleNamespace(zone="app", fresh=False))
        row = read_landing_rows(team, ports=ports)[-1]
    if case.startswith("moved-"):
        path = "app/moved" if case == "moved-in-reach" else "elsewhere/moved"
        (app / path).parent.mkdir(parents=True, exist_ok=True)
        (app / path).write_text("changed\n")
        git(app, "add", "--sparse", "-f", path)
        git(app, "commit", "-m", "move tip")
        git(repo, "update-ref", "refs/heads/zone/app", git(app, "rev-parse", "HEAD"))
    capsys.readouterr()
    ref = "refs/wuji/squash/app"
    before = ports.git_history.refs(str(repo), (ref,))
    args = SimpleNamespace(zone="app", message=None, fixes=[])
    if case in ("no-row", "moved-in-reach"):
        with pytest.raises(SystemExit) as stopped:
            cmd_squash(ports, team, args)
        assert stopped.value.code == 3
        output = capsys.readouterr().out
        assert "land zit app" in output
        assert "squash " not in output and "rework " not in output
        assert ports.git_history.refs(str(repo), (ref,)) == before
    else:
        cmd_squash(ports, team, args)
        assert ports.git_history.refs(str(repo), (ref,)) != before
        assert "squash " in capsys.readouterr().out
    if case != "no-row":
        assert row.get("passed") is True
        assert row.get("tip") == tip
        assert row["commit"] == tip


def test_rework_records_new_message(lone_case, capsys):
    ports, team, git, repo, _ = lone_case
    team.m["land"]["jin"] = 0
    ref = "refs/wuji/squash/app"
    cmd_zit(ports, team, SimpleNamespace(zone="app", fresh=False))
    cmd_squash(ports, team, SimpleNamespace(zone="app", message="first message", fixes=[]))
    first = git(repo, "rev-parse", ref)
    with approvals_lock(ports, team):
        save_approval(ports, team, "app", first, "review", None)
    capsys.readouterr()
    cmd_squash(ports, team, SimpleNamespace(zone="app", message="second message", fixes=[]))
    output = capsys.readouterr().out
    second = git(repo, "rev-parse", ref)
    assert second != first
    assert f" {second}" in output
    assert git(repo, "log", "-1", "--format=%B", second).startswith("second message")
    assert "approval carried" in output
    assert approved_commit(ports, team, "app") == second
