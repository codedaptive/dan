import os
import shutil
import subprocess
from pathlib import Path

import pytest
from dan.fakes.ccjin import FakeJin
from dan.landing.review import ended
from types import SimpleNamespace
import json
from dan.paths.env_prefix import env_prefix
from dan.program.landing import open_landing
from dan.program.wujiflow import workflow


def real_request(tmp_path, monkeypatch, *, lock=False, extra=False, checkpoint=False):
    binary = shutil.which("ccwuji")
    if binary is None:
        pytest.skip("ccwuji is not on PATH")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    for key, value in {
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
    }.items():
        monkeypatch.setenv(key, value)
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.invalid")
    (repo / "app").mkdir()
    (repo / "app/own.txt").write_text("before\n")
    (repo / "app/zone.txt").write_text("before\n")
    if lock:
        (repo / "app/Cargo.lock").write_text("original lock\n")
    git(repo, "add", "app")
    if extra:
        (repo / "other").mkdir()
        (repo / "other/x.txt").write_text("outside\n")
        git(repo, "add", "other")
    git(repo, "commit", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    remote = tmp_path / "origin.git"
    git(tmp_path, "init", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "push", "origin", "main")
    if checkpoint:
        backup = tmp_path / "backup.git"
        git(tmp_path, "init", "--bare", str(backup))
        git(repo, "remote", "add", "backup", "ssh://checkpoints.invalid/backup.git")
        git(repo, "config", f"url.{backup}.insteadOf", "ssh://checkpoints.invalid/backup.git")
        hook = backup / "hooks/pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        + ('heads_remote = "backup"\n[v2]\nsave_push = true\n' if checkpoint else '')
                        + '[land]\nenabled = true\nv55 = true\njin = 2\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    ports.history = workflow(proc=ports.proc, files=ports.files, clock=ports.clock, binary=binary)
    team = ports.team(manifest)
    wuji = ports.history.wuji
    wuji.initialize(repo, "main", "integration", {"app": ["app"]},
                    checkpoint_remote="backup" if checkpoint else None)
    wuji.zone_folder(repo, "app", tmp_path / "zone-app")
    request = tmp_path / "wo/app/rwt-R"
    wuji.request_folder(repo, "app", "rwt-R", request, ("app",))
    return repo, ports, team, wuji, request, base, git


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
    for args in (
        ("evidence", "add", "hotfix-tested", hot_tip, "--actor", "test", "--json"),
        ("publish-hotfix", hot_tip, "--no-push", "--actor", "test", "--json"),
        ("after-publish", "--move", "app", "--actor", "test", "--json"),
    ):
        subprocess.run([binary, *args], cwd=repo, check=True, capture_output=True, text=True)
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
    try:
        ended.cmd_join(ports, team, SimpleNamespace(wo="R"))
    except SystemExit as kept:
        assert kept.code == 6
    assert git(repo, "show", "zone/app:app/zone.txt") == "request change"
