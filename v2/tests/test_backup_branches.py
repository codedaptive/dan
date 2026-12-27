# codechi:test rit
"""Branch selection and detached job arguments over an in-memory checkout."""
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.team.constants import CT_HOME
from dan.team.team import Team
from dan.testing import scheduler as loop
from dan.testing.team import team_inputs, SAVE_PUSH_OFF

from loop_support import FakeTeam, make_runtime


@pytest.fixture
def repo(tmp_path):
    loop.repository(tmp_path, ("lane/a", "exchange", "integration"))
    return tmp_path


def runtime(repo, *, lab=False, manifest=None):
    team = FakeTeam(repo, [])
    team.mirror = SimpleNamespace(repo=repo, prefix="lane/", exchange="exchange", integration="integration",
                             base="main", lab=lab, m=manifest if manifest is not None else {})
    return make_runtime(team, herdr=object(), store=object(), transport=object())


@pytest.mark.parametrize("branches, lab, manifest, expected", [
    pytest.param(("landing",), False, {"land": {"enabled": True, "v55": False}},
                 ["lane/a", "exchange", "integration", "landing"], id="legacy-default-landing"),
    pytest.param((), False, {"land": {"enabled": True, "v55": False}},
                 ["lane/a", "exchange", "integration"], id="legacy-missing-landing"),
    pytest.param(("staged", "landing"), False, {"land": {"enabled": True, "landing": "staged", "v55": False}},
                 ["lane/a", "exchange", "integration", "staged"], id="legacy-custom-landing"),
    pytest.param(("landing",), True, {"land": {"enabled": True, "v55": False}},
                 ["lane/a", "exchange", "integration"], id="legacy-lab"),
    pytest.param(("landing",), False, {}, ["lane/a", "exchange", "integration"], id="v1"),
])
def test_backup_branches(repo, branches, lab, manifest, expected):
    for branch in branches:
        loop.machine.git.create_branch(str(repo), branch, "HEAD")
    assert runtime(repo, lab=lab, manifest=manifest).backup_branches() == expected


PRODUCTION_MANIFEST = str(CT_HOME / "teams" / "fake.toml")


@pytest.mark.parametrize("setting, expected", [
    pytest.param("", 60.0, id="default"),
    pytest.param("mirror_min = 15\n", 15.0, id="mirror-min"),
    pytest.param("backup_min = 0\n", 60.0, id="backup-min-ignored"),
])
def test_team_mirror_min(repo, tmp_path, monkeypatch, setting, expected):
    team = Team(*team_inputs(tmp_path, cfg=tomllib.loads(setting)), SAVE_PUSH_OFF)
    assert team.mirror_min == expected
    if setting == "backup_min = 0\n":
        rt, started = backup_runtime(repo, monkeypatch, None)
        rt.team.mirror_min = team.mirror_min
        rt.backup({}, 10 ** 6)
        count = len(started)
        assert count == 1
        argv = list(started[0].argv)
        pushes_lane = "refs/heads/lane/a:refs/backup/lane/a" in argv
        assert pushes_lane
        assert started[0].env["CT_REMOTE"] == str(repo / "backup.git")



@pytest.mark.parametrize("answer, count", [
    pytest.param(("git@host:r.git", True, "network remote origin: git@host:r.git"),
                 0, id="save-push-on-mirror-stops"),
    pytest.param((None, False, "save_push off"), 1, id="save-push-off-mirror-runs"),
])
def test_team_save_push_mirror(repo, tmp_path, monkeypatch, answer, count):
    team = Team(*team_inputs(tmp_path), save_push_answer=answer)
    rt, started = backup_runtime(repo, monkeypatch, ["lane/a"])
    rt.team.save_push = team.save_push
    st = {}
    rt.backup(st, 10 ** 6)
    assert len(started) == count
    if count:
        assert list(started[0].argv[3:]) == ["refs/heads/lane/a:refs/backup/lane/a"]
        assert "_save_push" not in st
    else:
        assert "_backup" not in st


def backup_runtime(repo, monkeypatch, branches, manifest=PRODUCTION_MANIFEST):
    loop.machine.git.set_config(str(repo), "remote.origin.url", str(repo / "origin.git"))
    rt = runtime(repo)
    rt.team.backup_remote = lambda: (str(repo / "backup.git"), "")
    rt.team.mirror_min, rt.team.manifest = 60, manifest
    if branches is not None:
        rt.backup_branches = lambda: branches
    started = []
    loop.capture_job(rt.ports.proc, sys.executable, started)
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
    count = len(started)
    assert count == 1
    job = started[0]
    argv, fields, new_session, stdin_devnull = list(job.argv), job.env, job.new_session, job.stdin == b""
    if case == "push-sweep":
        argv_matches = argv == [sys.executable, "-m", "dan.program.mirror",
                                "refs/heads/lane/a:refs/backup/lane/a", "refs/heads/exchange:refs/backup/exchange"]
        assert argv_matches
        assert fields["CT_REPO"] == str(repo)
        assert fields["CT_MANIFEST"] == PRODUCTION_MANIFEST
        assert fields["CT_REMOTE"] == str(repo / "backup.git")
        v1 = fields["CT_V1"]
        v1_matches = Path(v1) == CT_HOME / "bin" / "codeteam"
        assert v1_matches
        assert new_session is True
        assert stdin_devnull
    elif case == "empty-sweep":
        no_refs = argv[3:] == []
        assert no_refs
    else:
        assert fields["CT_MANIFEST"] == "/elsewhere/teams/jj.toml"
        refs_match = argv[3:] == (["refs/heads/lane/a:refs/backup/lane/a"] if case == "outside-push" else [])
        assert refs_match
