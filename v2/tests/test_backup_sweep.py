"""The loop's hourly mirror job sweeps whether or not it pushes.

With mirror off, a missing remote or mirror_min 0 the job still starts with nothing to push.
The job's shell script and v1's git are faked here; test_backup_branches.py runs them for real.
"""
import subprocess
from types import SimpleNamespace

import pytest

from conftest import FakeTeam
from codeteam2.scheduler import Runtime
from dan.team.constants import CT_HOME
from codeteam2.program import v1

PRODUCTION_MANIFEST = str(CT_HOME / "teams" / "fake.toml")
HOUR = 3600


def job(tmp_path, monkeypatch, *, manifest_keys, mirror_min, remote_exists):
    team = FakeTeam(tmp_path, [])
    team.t = SimpleNamespace(repo=tmp_path, m=manifest_keys)
    team.mirror_min, team.manifest = mirror_min, PRODUCTION_MANIFEST
    logs, gits, started = [], [], []
    rt = Runtime(team, log=logs.append, herdr=object(), store=object(), transport=object())
    rt.backup_branches = lambda: ["lane/a"]
    monkeypatch.setattr(v1, "git", lambda repo, *args, check=True: gits.append((repo, args, check)) or SimpleNamespace(
        returncode=0 if remote_exists else 2, stdout="", stderr=""))
    monkeypatch.setattr(subprocess, "Popen", lambda argv, **kw: started.append(
        (argv[4:], kw["env"]["CT_MANIFEST"], kw["env"].get("CT_REMOTE"))))
    return rt, started, gits, logs


@pytest.mark.parametrize("manifest_keys, mirror_min, remote_exists, times, remote, refs, git_remote, missing", [
    pytest.param({}, 60, True, (10 ** 6,), "origin", ["refs/heads/lane/a:refs/backup/lane/a"], "origin", False,
                 id="absent-origin"),
    pytest.param({"mirror_remote": "mirror"}, 60, True, (10 ** 6,), "mirror",
                 ["refs/heads/lane/a:refs/backup/lane/a"], "mirror", False, id="named-remote"),
    pytest.param({"mirror_remote": "git@host:team/x.git"}, 60, False, (10 ** 6,), "git@host:team/x.git",
                 ["refs/heads/lane/a:refs/backup/lane/a"], "git@host:team/x.git", False, id="url"),
    pytest.param({"mirror_remote": ""}, 60, True, (10 ** 6,), None, [], None, False, id="empty-sweep"),
    pytest.param({"local_only": True}, 60, True, (10 ** 6,), None, [], None, False, id="local-only-sweep"),
    pytest.param({}, 0, True, (10 ** 6, 10 ** 6 + HOUR - 1, 10 ** 6 + HOUR), None, [], None, False,
                 id="mirror-off-hourly-sweep"),
    pytest.param({}, 30, True, (10 ** 6, 10 ** 6 + 1799, 10 ** 6 + 1800), "origin",
                 ["refs/heads/lane/a:refs/backup/lane/a"], "origin", False, id="mirror-interval"),
    pytest.param({"mirror_remote": "missing"}, 60, False, (10 ** 6,), None, [], "missing", True,
                 id="missing-named-remote"),
])
def test_backup_sweep(tmp_path, monkeypatch, manifest_keys, mirror_min, remote_exists, times, remote, refs,
                      git_remote, missing):
    rt, started, gits, logs = job(tmp_path, monkeypatch, manifest_keys=manifest_keys, mirror_min=mirror_min,
                                  remote_exists=remote_exists)
    st = {}
    for now in times:
        rt.backup(st, now)
    if missing:
        assert len([line for line in logs if "missing" in line and
                    ("nothing" in line.lower() or "not pushed" in line.lower())]) == 1
    assert len(started) == (2 if len(times) > 1 else 1)
    assert [(job_refs, manifest) for job_refs, manifest, _ in started] == [(refs, PRODUCTION_MANIFEST)] * len(started)
    if remote is not None:
        assert all(job_remote == remote for _, _, job_remote in started)
    assert gits == ([(str(tmp_path), ("remote", "get-url", git_remote), False)] * len(started)
                    if git_remote else [])
