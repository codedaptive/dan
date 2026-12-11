import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import FakeTeam
from codeteam2.scheduler import Runtime
from codeteam2.team import CT_HOME, Team
from conftest import integration_module  # noqa: E402

# integration: every case here runs real git (the repo fixture; backup_runtime's remote and v1's git calls) or
# /bin/sh over fake tools on PATH (Orc-Codeteam-jj #4286, rule 11). The job's own choices are unit-tested in
# test_backup_sweep.py.
pytestmark = integration_module


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-b", "main")
    git(tmp_path, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-m", "initial")
    for branch in ("lane/a", "exchange", "integration"):
        git(tmp_path, "branch", branch)
    return tmp_path


def runtime(repo, *, lab=False, manifest=None):
    team = FakeTeam(repo, [])
    team.t = SimpleNamespace(repo=repo, prefix="lane/", exchange="exchange", integration="integration",
                             base="main", lab=lab, m=manifest if manifest is not None else {})
    return Runtime(team, herdr=object(), store=object(), transport=object())


@pytest.mark.parametrize("branches, lab, manifest, expected", [
    pytest.param(("landing",), False, {"land": {"enabled": True, "v55": False}},
                 ["lane/a", "exchange", "integration", "landing"], id="default-landing"),
    pytest.param((), False, {"land": {"enabled": True, "v55": False}},
                 ["lane/a", "exchange", "integration"], id="missing-landing"),
    pytest.param(("staged", "landing"), False, {"land": {"enabled": True, "landing": "staged", "v55": False}},
                 ["lane/a", "exchange", "integration", "staged"], id="custom-landing"),
    pytest.param(("landing",), True, {"land": {"enabled": True, "v55": False}},
                 ["lane/a", "exchange", "integration"], id="lab"),
    pytest.param(("landing",), False, {}, ["lane/a", "exchange", "integration"], id="v1"),
])
def test_backup_branches(repo, branches, lab, manifest, expected):
    for branch in branches:
        git(repo, "branch", branch)
    assert runtime(repo, lab=lab, manifest=manifest).backup_branches() == expected


# The hourly mirror's one background job: push, then v1's branch sweep (D452). Cron has not reached the remote since
# 2026-11-13 14:10, and the loop has, so the remote half of the sweep runs here.

PRODUCTION_MANIFEST = str(CT_HOME / "teams" / "fake.toml")       # a team cron's sweep covered


@pytest.mark.parametrize("setting, expected", [
    pytest.param("", 60.0, id="default"),
    pytest.param("mirror_min = 15\n", 15.0, id="mirror-min"),
    pytest.param("backup_min = 0\n", 60.0, id="backup-min-ignored"),
])
def test_team_mirror_min(repo, tmp_path, monkeypatch, setting, expected):
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'product = "scratch"\nrepo = "{repo}"\nbase = "main"\n'
                        f'worktree_root = "{tmp_path / "root"}"\n[v2]\n{setting}')
    team = Team(manifest)
    assert getattr(team, "mirror_min", None) == expected
    if setting == "backup_min = 0\n":
        git(repo, "remote", "add", "origin", str(repo / "origin.git"))
        started, real = [], subprocess.Popen

        def popen(argv, **kw):
            if argv[:1] != ["/bin/sh"]:
                return real(argv, **kw)
            started.append((argv, kw))

        monkeypatch.setattr(subprocess, "Popen", popen)
        Runtime(team, herdr=object(), store=object(), transport=object()).backup({}, 10 ** 6)
        assert len(started) == 1
        assert "refs/heads/lane/a:refs/heads/lane/a" in started[0][0]
        assert started[0][1]["env"].get("CT_REMOTE") == "origin"


def backup_runtime(repo, monkeypatch, branches, manifest=PRODUCTION_MANIFEST):
    git(repo, "remote", "add", "origin", str(repo / "origin.git"))
    rt = runtime(repo)
    rt.team.mirror_min, rt.team.manifest = 60, manifest
    rt.backup_branches = lambda: branches
    started, real = [], subprocess.Popen

    def popen(argv, **kw):          # only the backup's job is caught; v1's git calls run for real
        if argv[:1] != ["/bin/sh"]:
            return real(argv, **kw)
        started.append((argv, kw))
    monkeypatch.setattr(subprocess, "Popen", popen)
    return rt, started


@pytest.mark.parametrize("branches, manifest, case", [
    pytest.param(["lane/a", "exchange"], PRODUCTION_MANIFEST, "push-sweep", id="push-sweep"),
    pytest.param([], PRODUCTION_MANIFEST, "empty-sweep", id="empty-sweep"),
    pytest.param(["lane/a"], "/elsewhere/teams/jj.toml", "outside-push", id="outside-push"),
    pytest.param([], "/elsewhere/teams/jj.toml", "outside-empty", id="outside-empty"),
])
def test_backup_job(repo, monkeypatch, branches, manifest, case):
    rt, started = backup_runtime(repo, monkeypatch, branches, manifest=manifest)
    rt.backup({}, 10 ** 6)
    if case == "push-sweep":
        assert len(started) == 1, started
        argv, kw = started[0]
        assert argv == ["/bin/sh", "-c", Runtime.PUSH_THEN_SWEEP, "backup",
                        "refs/heads/lane/a:refs/heads/lane/a", "refs/heads/exchange:refs/heads/exchange"]
        env = kw["env"]
        assert env["CT_REPO"] == str(repo) and env["CT_MANIFEST"] == PRODUCTION_MANIFEST
        assert env.get("CT_REMOTE") == "origin"
        assert env["CT_V1"].endswith("/bin/codeteam") and Path(env["CT_V1"]).is_file(), env["CT_V1"]
        assert kw["start_new_session"] and kw["stdin"] == subprocess.DEVNULL
    elif case == "empty-sweep":
        assert [argv[4:] for argv, _ in started] == [[]], started
    elif case == "outside-push":
        assert [(argv[4:], kw["env"]["CT_MANIFEST"]) for argv, kw in started] == [
            (["refs/heads/lane/a:refs/heads/lane/a"], "")], started
    else:
        assert started == []


def fake_tools(tmp_path, push_rc):
    """A git and a v1 that write their arguments to calls.txt; the git push answers push_rc, and 1 for any push naming
    "refused" (a ref the repo's pre-push hook turns down: the hook fails the whole push). git rev-parse answers
    quietly: no branch for a ref naming "gone", one for any other."""
    calls, tools = tmp_path / "calls.txt", tmp_path / "tools"
    tools.mkdir()
    for name, rc in (("git", push_rc), ("codeteam", 0)):
        verify = ('if [ "$3" = rev-parse ]; then case "$*" in *gone*) exit 1;; esac; exit 0; fi\n'
                  f'case "$*" in *refused*) echo "{name} $*" >> "{calls}"; exit 1;; esac\n') if name == "git" else ""
        (tools / name).write_text(f'#!/bin/sh\n{verify}echo "{name} $*" >> "{calls}"\nexit {rc}\n')
        (tools / name).chmod(0o755)
    return calls, tools


def run_job(tools, *refspecs, manifest="/m.toml", remote="origin", out=None):
    env = {"PATH": f"{tools}:/usr/bin:/bin", "CT_REPO": "/r", "CT_V1": str(tools / "codeteam"),
           "CT_MANIFEST": manifest, "CT_REMOTE": remote}
    return subprocess.run(["/bin/sh", "-c", Runtime.PUSH_THEN_SWEEP, "backup", *refspecs], env=env,
                          stdout=out).returncode


def test_the_sweep_runs_after_the_push_whatever_the_push_answered(tmp_path):
    calls, tools = fake_tools(tmp_path, push_rc=1)
    assert run_job(tools, "refs/heads/a:refs/heads/a") == 0
    assert calls.read_text().splitlines() == ["git -C /r push --force origin refs/heads/a:refs/heads/a",
                                              "codeteam sweep-branches /m.toml"]


def test_with_no_refspecs_the_job_only_sweeps(tmp_path):
    calls, tools = fake_tools(tmp_path, push_rc=0)
    assert run_job(tools) == 0
    assert calls.read_text().splitlines() == ["codeteam sweep-branches /m.toml"]


def test_with_no_manifest_the_job_only_pushes(tmp_path):
    calls, tools = fake_tools(tmp_path, push_rc=0)
    assert run_job(tools, "refs/heads/a:refs/heads/a", manifest="") == 0
    assert calls.read_text().splitlines() == ["git -C /r push --force origin refs/heads/a:refs/heads/a"]


def test_a_branch_gone_since_the_list_is_left_out_of_the_push(tmp_path):
    """moot, 2026-11-14 06:04: a landing deleted docs-stamp-5218f2eb2d between the list and the push, and git refused
    the whole push (src refspec does not match any), so none of the 98 branches went."""
    calls, tools = fake_tools(tmp_path, push_rc=0)
    assert run_job(tools, "refs/heads/a:refs/heads/a", "refs/heads/gone:refs/heads/gone", "refs/heads/b:refs/heads/b") == 0
    assert calls.read_text().splitlines() == [
        "git -C /r push --force origin refs/heads/a:refs/heads/a refs/heads/b:refs/heads/b",
        "codeteam sweep-branches /m.toml"]


def test_when_every_branch_is_gone_only_the_sweep_runs(tmp_path):
    calls, tools = fake_tools(tmp_path, push_rc=0)
    assert run_job(tools, "refs/heads/gone:refs/heads/gone") == 0
    assert calls.read_text().splitlines() == ["codeteam sweep-branches /m.toml"]


def test_a_refused_branch_holds_back_only_itself(tmp_path):
    """moot, 2026-11-16 09:05-13:05: its pre-push hook (R-154) refused wo/orc/ce-zone-test-one-twins, which fails the
    whole push, and five hourly backups of about 99 branches went nowhere (D530)."""
    calls, tools = fake_tools(tmp_path, push_rc=0)
    log = tmp_path / "backup.log"
    with log.open("w") as out:
        assert run_job(tools, "refs/heads/a:refs/heads/a", "refs/heads/refused:refs/heads/refused",
                       "refs/heads/b:refs/heads/b", remote="mirror", out=out) == 0
    assert calls.read_text().splitlines() == [
        "git -C /r push --force mirror refs/heads/a:refs/heads/a refs/heads/refused:refs/heads/refused "
        "refs/heads/b:refs/heads/b",
        "git -C /r push --force mirror refs/heads/a:refs/heads/a",
        "git -C /r push --force mirror refs/heads/refused:refs/heads/refused",
        "git -C /r push --force mirror refs/heads/b:refs/heads/b",
        "codeteam sweep-branches /m.toml"]
    assert log.read_text().splitlines() == ["backup: the push of 3 branches failed; pushing each on its own",
                                            "backup: not pushed: refs/heads/refused"]


def test_a_whole_push_that_goes_is_not_repeated_branch_by_branch(tmp_path):
    calls, tools = fake_tools(tmp_path, push_rc=0)
    assert run_job(tools, "refs/heads/a:refs/heads/a", "refs/heads/b:refs/heads/b") == 0
    assert calls.read_text().splitlines() == [
        "git -C /r push --force origin refs/heads/a:refs/heads/a refs/heads/b:refs/heads/b",
        "codeteam sweep-branches /m.toml"]
