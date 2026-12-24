# codechi:test zit
import json
import os
import subprocess
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.adapters.proc import ProcAdapter
from dan.fakes.clock import FakeClock
from dan.fakes.team import RequestTeam
from dan.landing.land_files import POSITIONS_FILE
from dan.landing.positions.guard import cmd_accept_positions
from dan.landing.publication import gate
from dan.landing.publication.followups import close_published_fixes, commit_header
from dan.landing.publication.rows import published_row
from dan.paths.fault_log import fault_log_path
from dan.paths.landing import PUBLISHED_FILE
from dan.program.wujiflow import workflow
from dan.testing.landing_folders import folder_case


@pytest.fixture
def real_case(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    ports.files = LocalFiles()
    ports.proc = ProcAdapter()
    ports.clock = FakeClock(1800000000)
    ports.home = str(tmp_path / "home")
    ports.env = dict(os.environ)
    ports.git_history = GitAdapter(ports.proc, ports.files, env=ports.env)
    ports.history_git = workflow(files=ports.files, proc=ports.proc, clock=ports.clock)._git
    ports.published_row = partial(published_row, ports)
    ports.commit_header = partial(commit_header, ports)
    ports.close_published_fixes = partial(close_published_fixes, ports)
    ports.output = print
    ports.error = print
    docs_jobs = []
    ports.docs_queue = lambda: SimpleNamespace(append_docs_job=lambda *job: docs_jobs.append(job))
    team = RequestTeam(ports, root=tmp_path)
    team.lab = False
    team.m = {"base": "develop-1.x", "land": {"jin": 2}}

    def git(*args):
        return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
                              cwd=team.repo, capture_output=True, text=True, check=True).stdout.strip()

    git("init", "-b", "develop-1.x")
    (team.repo / "hotfix").write_text("old\n")
    (team.repo / "unrelated").write_text("old\n")
    git("add", ".")
    git("commit", "-m", "base")
    old = git("rev-parse", "HEAD")
    git("branch", "integration")
    other = tmp_path / "other"
    git("worktree", "add", "--detach", str(other), "HEAD")
    (other / "hotfix").write_text("new\n")
    (other / "added").write_text("new file\n")
    git("-C", str(other), "add", "hotfix", "added")
    git("-C", str(other), "commit", "-m", "hotfix")
    target = git("-C", str(other), "rev-parse", "HEAD")
    return ports, team, git, old, target, other


@pytest.mark.parametrize("scenario,refused", [
    pytest.param("other-worktree-on-base", True, id="other-worktree-on-base"),
    pytest.param("team-repo-staged", True, id="team-repo-staged"),
    pytest.param("team-repo-unstaged", True, id="team-repo-unstaged"),
    pytest.param("untracked-added", True, id="untracked-at-added-path"),
    pytest.param("clean-team-repo-on-base", False, id="clean-team-repo-on-base"),
    pytest.param("unrelated-untracked", False, id="unrelated-untracked"),
    pytest.param("dirty-detached", False, id="dirty-detached"),
])
def test_publish_checked_out(real_case, tmp_path, capsys, scenario, refused):
    ports, team, git, old, target, other = real_case
    checkout = team.repo
    if scenario == "other-worktree-on-base":
        git("checkout", "--detach")
        git("-C", str(other), "checkout", "develop-1.x")
        checkout = other
    if scenario == "dirty-detached":
        git("checkout", "--detach")
    if scenario in ("other-worktree-on-base", "team-repo-staged", "team-repo-unstaged", "dirty-detached"):
        (checkout / "unrelated").write_text("edited\n")
        if scenario in ("other-worktree-on-base", "team-repo-staged"):
            git("-C", str(checkout), "add", "unrelated")
    if scenario in ("untracked-added", "unrelated-untracked"):
        name = "added" if scenario == "untracked-added" else "scratch"
        (checkout / name).write_text("keep me\n")
    before = git("-C", str(checkout), "status", "--porcelain")
    git("update-ref", "refs/heads/integration", target, old)
    integration = tmp_path / "integration"
    git("worktree", "add", "--detach", str(integration), target)
    ports.history.wuji.trees[target] = {}
    calls = []

    def publish(folder, base, integration, expected):
        calls.append(base)
        git("update-ref", "refs/heads/develop-1.x", target, old)
        return target

    ports.history.publish = publish
    rec = {"change_id": "A", "commit": "squash", "zone": "app", "g7_tested": target, "result_ids": []}
    stopped = None
    try:
        result = gate.publish(ports, team, rec, integration, old, recheck=True, passed=True,
                              comments=False, no_new_failure=False)
    except SystemExit as exc:
        stopped = exc
    if refused:
        assert stopped is not None and stopped.code == 5
        assert str(checkout) in capsys.readouterr().err
        assert git("rev-parse", "develop-1.x") == old
        assert calls == []
        assert git("-C", str(checkout), "status", "--porcelain") == before
        if scenario == "untracked-added":
            assert (checkout / "added").read_text() == "keep me\n"
        else:
            assert (checkout / "unrelated").read_text() == "edited\n"
        fault_log = fault_log_path(ports.home)
        assert fault_log.exists()
        faults = fault_log.read_text().splitlines()
        assert len(faults) == 1 and str(checkout) in faults[0]
    else:
        assert stopped is None
        assert result == ([], None, target)
        assert git("rev-parse", "develop-1.x") == target
        assert calls == ["develop-1.x"]
        if scenario == "unrelated-untracked":
            assert (checkout / "scratch").read_text() == "keep me\n"


@pytest.mark.parametrize("scenario", [
    pytest.param("team-repo", id="team-repo"),
    pytest.param("other-worktree", id="other-worktree"),
    pytest.param("unrelated-untracked", id="unrelated-untracked"),
    pytest.param("already-matching", id="already-matching"),
    pytest.param("edited-after-move", id="edited-after-move"),
    pytest.param("deletes-tracked", id="deletes-tracked"),
    pytest.param("interrupted", id="interrupted"),
])
def test_follow_checked_out_base(real_case, tmp_path, capsys, scenario):
    from dan.landing.publication.follow_checked_out_base import follow_checked_out_base

    ports, team, git, old, target, other = real_case
    checkout = team.repo
    if scenario in ("deletes-tracked", "interrupted"):
        git("-C", str(other), "rm", "unrelated")
        git("-C", str(other), "commit", "-m", "delete tracked file")
        target = git("-C", str(other), "rev-parse", "HEAD")
    if scenario == "other-worktree":
        git("checkout", "--detach")
        git("-C", str(other), "checkout", "develop-1.x")
        checkout = other
    if scenario == "unrelated-untracked":
        (checkout / "scratch").write_text("keep me\n")
    git("update-ref", "refs/heads/integration", target, old)
    integration = tmp_path / "integration"
    git("worktree", "add", "--detach", str(integration), target)
    ports.history.wuji.trees[target] = {}

    def publish(folder, base, integration, expected):
        git("update-ref", "refs/heads/develop-1.x", target, old)
        return target

    ports.history.publish = publish
    rec = {"change_id": "A", "commit": "squash", "zone": "app", "g7_tested": target, "result_ids": []}
    assert gate.publish(ports, team, rec, integration, old, recheck=True, passed=True,
                        comments=False, no_new_failure=False) == ([], None, target)
    if scenario == "already-matching":
        git("-C", str(checkout), "read-tree", "--reset", "-u", target)
    if scenario == "edited-after-move":
        (checkout / "unrelated").write_text("after move\n")
        before = git("-C", str(checkout), "status", "--porcelain")
        with pytest.raises(SystemExit) as stop:
            follow_checked_out_base(ports, team, old, target, "A")
        assert stop.value.code == 5
        err = capsys.readouterr().err
        assert str(checkout) in err and "unrelated" in err
        assert (checkout / "unrelated").read_text() == "after move\n"
        assert git("-C", str(checkout), "status", "--porcelain") == before
        assert git("rev-parse", "develop-1.x") == target
        fault_log = fault_log_path(ports.home)
        assert fault_log.exists()
        faults = fault_log.read_text().splitlines()
        assert len(faults) == 1 and str(checkout) in faults[0]
        return
    if scenario == "interrupted":
        mode = checkout.stat().st_mode
        checkout.chmod(0o555)
        try:
            with pytest.raises(SystemExit) as stop:
                follow_checked_out_base(ports, team, old, target, "A")
        finally:
            checkout.chmod(mode)
        assert stop.value.code == 5
        assert str(checkout) in capsys.readouterr().err
        faults = fault_log_path(ports.home).read_text().splitlines()
        assert len(faults) == 1 and str(checkout) in faults[0]
        assert git("rev-parse", "develop-1.x") == target
        assert git("-C", str(checkout), "diff", "--cached", "--name-only", old) != ""
    follow_checked_out_base(ports, team, old, target, "A")
    assert git("-C", str(checkout), "symbolic-ref", "HEAD") == "refs/heads/develop-1.x"
    assert git("-C", str(checkout), "diff", "--cached", target) == ""
    assert git("-C", str(checkout), "diff", target) == ""
    assert (checkout / "hotfix").read_text() == "new\n"
    if scenario in ("deletes-tracked", "interrupted"):
        assert not (checkout / "unrelated").exists()
    if scenario == "unrelated-untracked":
        assert (checkout / "scratch").read_text() == "keep me\n"
    if scenario == "already-matching":
        follow_checked_out_base(ports, team, old, target, "A")
        assert git("-C", str(checkout), "diff", target) == ""


@pytest.mark.parametrize("scenario,refused", [
    pytest.param("stale", True, id="stale"),
    pytest.param("stale-unstaged", True, id="stale-unstaged"),
    pytest.param("in-step", False, id="in-step"),
    pytest.param("head-elsewhere", False, id="head-elsewhere"),
])
def test_accept_positions_checked_out(real_case, capsys, scenario, refused):
    ports, team, git, old, target, _ = real_case
    positions = team.dir / POSITIONS_FILE
    team.save_record(positions, {"refs": {"refs/heads/develop-1.x": old, "refs/heads/integration": old}})
    before = positions.read_bytes()
    if scenario == "head-elsewhere":
        git("checkout", "--detach")
    git("update-ref", "refs/heads/develop-1.x", target, old)
    if scenario == "in-step":
        git("read-tree", "--reset", "-u", target)
    if scenario == "stale-unstaged":
        git("read-tree", "--reset", target)
    (team.repo / "unrelated").write_text("staged\n")
    git("add", "unrelated")
    if refused:
        with pytest.raises(SystemExit) as stop:
            cmd_accept_positions(ports, team, None)
        assert stop.value.code == 5
        err = capsys.readouterr().err
        assert str(team.repo) in err and "hotfix" in err
        assert positions.read_bytes() == before
        assert not (team.dir / PUBLISHED_FILE).exists()
    else:
        cmd_accept_positions(ports, team, None)
        assert json.loads(positions.read_text())["refs"]["refs/heads/develop-1.x"] == target
        rows = [json.loads(line) for line in (team.dir / PUBLISHED_FILE).read_text().splitlines()]
        assert [row["change_id"] for row in rows] == [target]
    assert git("diff", "--cached", "--name-only").splitlines().count("unrelated") == 1
