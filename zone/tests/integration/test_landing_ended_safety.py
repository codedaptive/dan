import json
import shutil
import subprocess

import pytest
from dan.fakes.ccjin import FakeJin
from dan.landing.review import ended

from real_requests import real_request


@pytest.mark.parametrize("case", ["push-refused"])
def test_ended_pass_keeps_request_when_checkpoint_refused(tmp_path, monkeypatch, capsys, case):
    repo, ports, team, wuji, tree, base, git = real_request(tmp_path, monkeypatch, checkpoint=True)
    ports.home = tmp_path / "home"
    team.m["land"]["jin"] = 0
    (tree / "app/own.txt").write_text("request change\n")
    wuji.save(tree, ("app/own.txt",), "request change")
    zone_tip = git(repo, "rev-parse", "zone/app")
    rec = dict(wo="R", zone="app", workspace="rwt-R", bookmark="zone/app", tree=str(tree),
               zone_boundary=base, paths=["app"], cut="2020-01-01T00:00:00+00:00")
    team.save_wo(rec)
    team.cfg["check_command"] = ["python3", "-c", "print('{\"exit\": 0}')"]
    ports.jin = FakeJin(ports.clock, {}, recorded=False)

    ended._finish_ended_folders_finish(team, rec, ports=ports)
    assert tree.exists()
    assert git(repo, "rev-parse", "zone/app") == zone_tip
    assert "joined" not in team.wo("R")
    assert "kept R: tool-check exit 7" in capsys.readouterr().out
    assert team.wo("R")["known_failure"]["exit"] == 7
    assert git(tmp_path / "backup.git", "for-each-ref", "--format=%(objectname)") == ""


@pytest.mark.parametrize("case", ["resolved"])
def test_ended_pass_never_joins_after_a_conflict(tmp_path, monkeypatch, capsys, case):
    repo, ports, team, wuji, tree, base, git = real_request(tmp_path, monkeypatch)
    team.m["land"]["jin"] = 0
    (tree / "app/own.txt").write_text("request change\n")
    wuji.save(tree, ("app/own.txt",), "request change")
    zone_tree = tmp_path / "zone-app"
    (zone_tree / "app/own.txt").write_text("zone change\n")
    git(zone_tree, "add", "app/own.txt")
    git(zone_tree, "commit", "-m", "zone change")
    zone_tip = git(repo, "rev-parse", "zone/app")
    rec = dict(wo="R", zone="app", workspace="rwt-R", bookmark="zone/app", tree=str(tree),
               zone_boundary=base, paths=["app"], cut="2020-01-01T00:00:00+00:00")
    team.save_wo(rec)
    team.cfg["check_command"] = ["python3", "-c", "print('{\"exit\": 0}')"]
    ports.jin = FakeJin(ports.clock, {}, recorded=False)

    ended._finish_ended_folders_finish(team, rec, ports=ports)
    first_output = capsys.readouterr().out
    assert git(repo, "rev-parse", "zone/app") == zone_tip
    assert "join exit 2" in first_output
    first = subprocess.run([shutil.which("ccwuji"), "resolve"], cwd=tree, capture_output=True, text=True)
    assert "<<<<<<<" in (tree / "app/own.txt").read_text(), (first.stdout, first.stderr)
    (tree / "app/own.txt").write_text("resolved change\n")
    resolved = subprocess.run([shutil.which("ccwuji"), "resolve"], cwd=tree, capture_output=True, text=True)
    assert resolved.returncode == 0, (resolved.stdout, resolved.stderr)
    assert git(tree, "merge-base", "HEAD", "zone/app") == zone_tip

    ended._finish_ended_folders_finish(team, team.wo("R"), ports=ports)
    second_output = capsys.readouterr().out
    assert git(repo, "rev-parse", "zone/app") == zone_tip
    assert tree.exists()
    assert "joined" not in team.wo("R")
    assert any(line.startswith("kept R: ") for line in second_output.splitlines())


@pytest.mark.parametrize("case", ["head-moved"])
def test_ended_join_records_no_check_the_head_moved_under(tmp_path, monkeypatch, case):
    repo, ports, team, wuji, tree, base, git = real_request(tmp_path, monkeypatch)
    team.m["land"]["jin"] = 0
    (tree / "app/own.txt").write_text("request change\n")
    wuji.save(tree, ("app/own.txt",), "request change")
    initial_head = git(tree, "rev-parse", "HEAD")
    zone_tip = git(repo, "rev-parse", "zone/app")
    team.save_wo(dict(wo="R", zone="app", workspace="rwt-R", bookmark="zone/app", tree=str(tree),
                      zone_boundary=base, paths=["app"], cut="2020-01-01T00:00:00+00:00"))
    team.cfg["check_command"] = ["python3", "-c", (
        "from pathlib import Path; import subprocess; "
        "Path('app/during-check.txt').write_text('new work\\n'); "
        "subprocess.run(['git', 'add', 'app/during-check.txt'], check=True); "
        "subprocess.run(['git', 'commit', '-m', 'during check'], check=True, stdout=subprocess.DEVNULL); "
        "print('{\"exit\": 0}')"
    )]
    ports.jin = FakeJin(ports.clock, {}, recorded=False)
    monkeypatch.setattr(ports.git_history, "sparse_paths", lambda tree: (".",))

    ended._finish_ended_folders_join(team, team.wo("R"), ports=ports)
    assert git(repo, "rev-parse", "zone/app") == zone_tip
    assert tree.exists()
    head = git(tree, "rev-parse", "HEAD")
    assert head != initial_head
    assert "joined" not in team.wo("R")
    checks = team.dir / "checks" / "R.jsonl"
    rows = [json.loads(line) for line in checks.read_text().splitlines()] if checks.exists() else []
    assert not any(row["commit"] == head for row in rows)
