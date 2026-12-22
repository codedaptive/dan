# codechi:test rit
"""The loop's hourly mirror job sweeps whether or not it pushes.

With mirror off, a missing remote or mirror_min 0 the job still starts with nothing to push.
The job's shell script and v1's git are faked here; test_backup_branches.py runs them for real.
"""
from types import SimpleNamespace

import pytest
from dan.team.constants import CT_HOME
from dan.testing import scheduler as loop

from loop_support import FakeTeam, make_runtime

PRODUCTION_MANIFEST = str(CT_HOME / "teams" / "fake.toml")
HOUR = 3600


def job(tmp_path, monkeypatch, *, manifest_keys, mirror_min, remote_exists):
    team = FakeTeam(tmp_path, [])
    team.mirror = SimpleNamespace(repo=tmp_path, m=manifest_keys)
    team.mirror_min, team.manifest = mirror_min, PRODUCTION_MANIFEST
    logs, gits, started = [], [], []
    rt = make_runtime(team, log=logs.append, herdr=object(), store=object(), transport=object())
    rt.backup_branches = lambda: ["lane/a"]
    git = loop.repository(tmp_path)
    if remote_exists:
        git.set_config(str(tmp_path), f"remote.{manifest_keys.get('mirror_remote', 'origin')}.url", "/mirror")
    query = git.has_remote

    def has_remote(repo, name):
        gits.append((repo, name))
        return query(repo, name)

    monkeypatch.setattr(git, "has_remote", has_remote)
    loop.capture_job(rt.ports.proc, "/bin/sh", started)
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
    started = [(list(job.argv[4:]), job.env["CT_MANIFEST"], job.env["CT_REMOTE"]) for job in started]
    if missing:
        warned_once = len([line for line in logs if "missing" in line and
                           ("nothing" in line.lower() or "not pushed" in line.lower())]) == 1
        assert warned_once
    count_matches = len(started) == (2 if len(times) > 1 else 1)
    assert count_matches
    jobs = [(job_refs, manifest) for job_refs, manifest, _ in started]
    jobs_match = jobs == [(refs, PRODUCTION_MANIFEST)] * len(started)
    assert jobs_match
    if remote is not None:
        assert all(job_remote == remote for _, _, job_remote in started)
    queries_match = gits == ([(str(tmp_path), git_remote)] * len(started)
                             if git_remote else [])
    assert queries_match
