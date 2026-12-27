# codechi:test zit
import shutil
import subprocess
from types import SimpleNamespace

import pytest
from dan.fakes.ccjin import FakeJin
from dan.landing.review import ended

from real_requests import real_request


@pytest.mark.parametrize("case", ["paused"])
def test_ended_pass_retries_a_join_the_zone_pause_refused(tmp_path, monkeypatch, capsys, case):
    repo, ports, team, wuji, tree, base, git = real_request(tmp_path, monkeypatch)
    team.m["land"]["jin"] = 0
    zone_tree = tmp_path / "zone-app"
    (zone_tree / "app/own.txt").write_text("zone change\n")
    git(zone_tree, "add", "app/own.txt")
    git(zone_tree, "commit", "-m", "zone change")
    hot = tmp_path / "hot"
    git(repo, "worktree", "add", "--detach", str(hot), base)
    (hot / "app/own.txt").write_text("hotfix change\n")
    git(hot, "commit", "-am", "hotfix")
    hot_tip = git(hot, "rev-parse", "HEAD")
    git(repo, "branch", "integration", "main")
    binary = shutil.which("ccwuji")
    git(repo, "checkout", "--detach")
    for args in (
        ("evidence", "add", "hotfix-tested", hot_tip, "--actor", "test", "--json"),
        ("publish-hotfix", hot_tip, "--no-push", "--actor", "test", "--json"),
        ("after-publish", "--move", "app", "--actor", "test", "--json"),
    ):
        done = subprocess.run([binary, *args], cwd=repo, capture_output=True, text=True)
        assert done.returncode == 0, (done.stdout, done.stderr)
    zone_tip = git(repo, "rev-parse", "zone/app")
    (tree / "app/zone.txt").write_text("request change\n")
    wuji.save(tree, ("app/zone.txt",), "request change")
    rec = dict(wo="R", zone="app", workspace="rwt-R", bookmark="zone/app", tree=str(tree),
               zone_boundary=base, paths=["app"], cut="2020-01-01T00:00:00+00:00")
    team.save_wo(rec)
    team.cfg["check_command"] = ["python3", "-c", "print('{\"exit\": 0}')"]
    ports.jin = FakeJin(ports.clock, {}, recorded=False)

    ended._finish_ended_folders_finish(team, rec, ports=ports)
    first_output = capsys.readouterr().out
    assert "join exit 2" in first_output
    assert git(repo, "rev-parse", "zone/app") == zone_tip
    assert "joined" not in team.wo("R")
    assert "finish_moved" not in team.wo("R")
    assert team.wo("R")["known_failure"]["zone_tip"] == zone_tip

    first = subprocess.run([binary, "resolve", "--actor", "test"], cwd=zone_tree, capture_output=True, text=True)
    assert "<<<<<<<" in (zone_tree / "app/own.txt").read_text(), (first.stdout, first.stderr)
    (zone_tree / "app/own.txt").write_text("resolved change\n")
    resolved = subprocess.run([binary, "resolve", "--actor", "test"], cwd=zone_tree, capture_output=True, text=True)
    assert resolved.returncode == 0, (resolved.stdout, resolved.stderr)

    ended._finish_ended_folders_finish(team, team.wo("R"), ports=ports)
    lifted = git(repo, "rev-parse", "zone/app")
    assert lifted != zone_tip
    assert git(tree, "merge-base", "HEAD", "zone/app") == lifted, capsys.readouterr().out
    assert ended.tool_check(ports, team, tree, "R", []) == 0
    ended.cmd_join(ports, team, SimpleNamespace(wo="R"))
    assert tree.exists()
    assert team.wo_file("R").exists()
    assert git(repo, "show", "zone/app:app/zone.txt") == "request change"
