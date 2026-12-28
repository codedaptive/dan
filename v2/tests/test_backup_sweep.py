# codechi:test rit
import sys
from types import SimpleNamespace

import pytest
from dan.team.constants import CT_HOME
from dan.testing import scheduler as loop

from loop_support import FakeTeam, make_runtime

PRODUCTION_MANIFEST = str(CT_HOME / "teams" / "fake.toml")
HOUR = 3600
R = "https://user:token@host/x?access_token=y"


def job(tmp_path, *, mirror_min, target, save_push=False):
    team = FakeTeam(tmp_path, [])
    team.save_push = save_push
    team.mirror = SimpleNamespace(repo=tmp_path, m={})
    team.mirror_min, team.manifest = mirror_min, PRODUCTION_MANIFEST
    if isinstance(target, Exception):
        def raise_target():
            raise target
        team.backup_remote = raise_target
    elif target is not None:
        team.backup_remote = lambda: target
    logs, started = [], []
    rt = make_runtime(team, log=logs.append, herdr=object(), store=object(), transport=object())
    rt.backup_branches = lambda: ["lane/a"]
    git = loop.repository(tmp_path)
    git.set_config(str(tmp_path), "remote.origin.url", "/mirror")
    loop.capture_job(rt.ports.proc, sys.executable, started)
    return rt, started, logs


@pytest.mark.parametrize("mirror_min, target, times, remote, refs, count, warning, said", [
    pytest.param(60, None, (10 ** 6,), "", [], 1, None, None, id="no-target-wired"),
    pytest.param(60, ("mirror", ""), (10 ** 6,), "mirror",
                 ["refs/heads/lane/a:refs/backup/lane/a"], 1, None, None, id="named-remote"),
    pytest.param(60, ("git@host:team/x.git", ""), (10 ** 6,), "git@host:team/x.git",
                 ["refs/heads/lane/a:refs/backup/lane/a"], 1, None, None, id="url"),
    pytest.param(60, ("/backups/x-backup.git", ""), (10 ** 6,), "/backups/x-backup.git",
                 ["refs/heads/lane/a:refs/backup/lane/a"], 1, None, None, id="path"),
    pytest.param(60, ("", "Backup refused: mirror_remote names origin."), (10 ** 6,), "", [], 1, None, None,
                 id="refused-sweep"),
    pytest.param(60, ("", ""), (10 ** 6,), "", [], 1, None, None, id="empty-sweep"),
    pytest.param(60, None, (10 ** 6, 10 ** 6 + HOUR, 10 ** 6 + 2 * HOUR), "", [], 3, "", None,
                 id="no-target-says-once"),
    pytest.param(60, ("", "Backup refused: mirror_remote names origin."),
                 (10 ** 6, 10 ** 6 + HOUR, 10 ** 6 + 2 * HOUR), "", [], 3, "Backup refused", None,
                 id="refused-says-once"),
    pytest.param(0, ("mirror", ""), (10 ** 6, 10 ** 6 + HOUR - 1, 10 ** 6 + HOUR), "", [], 2, None, None,
                 id="interval-0-no-push-hourly-sweep"),
    pytest.param(-5, ("mirror", ""), (10 ** 6, 10 ** 6 + HOUR - 1, 10 ** 6 + HOUR), "", [], 2, None, None,
                 id="interval-negative-no-push-hourly-sweep"),
    pytest.param(30, ("mirror", ""), (10 ** 6, 10 ** 6 + 1799, 10 ** 6 + 1800), "mirror",
                 ["refs/heads/lane/a:refs/backup/lane/a"], 2, None, None, id="mirror-interval"),
    pytest.param(60, ("https://u:tok@host/x.git", ""), (10 ** 6,), "https://u:tok@host/x.git",
                 ["refs/heads/lane/a:refs/backup/lane/a"], 1, None,
                 "mirror: pushing 1 branch(es) to https://host/x.git, then sweep-branches, in the background "
                 "(team/v2/backup.log)", id="url-credentials"),
    pytest.param(60, ("", "Cannot create backup mirror https://u:tok@host/x.git: denied"), (10 ** 6,), "", [], 1, None,
                 "mirror: no backup target (Cannot create backup mirror https://host/x.git: denied); nothing pushed",
                 id="reason-credentials"),
    pytest.param(60, RuntimeError("git: https://u:tok@host/x.git unreachable"), (10 ** 6,), "", [], 0, None,
                 "backup skipped: RuntimeError: git: https://host/x.git unreachable", id="error-credentials"),
    pytest.param(60, (R, ""), (10 ** 6,), R, ["refs/heads/lane/a:refs/backup/lane/a"], 1, None,
                 "mirror: pushing 1 branch(es) to https://host/x, then sweep-branches, in the background "
                 "(team/v2/backup.log)", id="url-query-credentials"),
    pytest.param(60, ("", "Cannot create backup mirror " + R + ": denied"), (10 ** 6,), "", [], 1, None,
                 "mirror: no backup target (Cannot create backup mirror https://host/x denied); nothing pushed",
                 id="reason-query-credentials"),
    pytest.param(60, RuntimeError("git: " + R + " unreachable"), (10 ** 6,), "", [], 0, None,
                 "backup skipped: RuntimeError: git: https://host/x unreachable", id="error-query-credentials"),
    pytest.param(60, ("ssh://git:token@host/x?access_token=y", ""), (10 ** 6,), "ssh://git:token@host/x?access_token=y",
                 ["refs/heads/lane/a:refs/backup/lane/a"], 1, None,
                 "mirror: pushing 1 branch(es) to ssh://git@host/x, then sweep-branches, in the background "
                 "(team/v2/backup.log)", id="ssh-password-query"),
])
def test_backup_sweep(tmp_path, mirror_min, target, times, remote, refs, count, warning, said):
    rt, started, logs = job(tmp_path, mirror_min=mirror_min, target=target)
    st = {}
    for now in times:
        rt.backup(st, now)
    assert len(started) == count
    assert [(list(job.argv[3:]), job.env["CT_MANIFEST"], job.env["CT_REMOTE"]) for job in started] == [
        (refs, PRODUCTION_MANIFEST, remote)
    ] * count
    assert all(secret not in line for line in logs for secret in ("user:", "token", "access_token"))
    if warning is not None:
        warnings = [line for line in logs if "nothing pushed" in line]
        assert len(warnings) == 1
        assert warning in warnings[0]
    if said is not None:
        assert said in logs


@pytest.mark.parametrize("case, child_min, child_s", [
    pytest.param("held", None, None, id="second-start-while-held-skipped-one-line"),
    pytest.param("dead", None, None, id="dead-holder-taken-over"),
    pytest.param("state", None, None, id="started-and-succeeded"),
    pytest.param("env", None, "1200.0", id="env-carries-default-deadlines"),
    pytest.param("env", 1, "60.0", id="env-carries-custom-deadline"),
])
def test_backup_bounded(tmp_path, case, child_min, child_s):
    rt, started, logs = job(tmp_path, mirror_min=60, target=("mirror", ""))
    if child_min is not None:
        rt.team.mirror_child_min = child_min
    st = {}
    rt.backup(st, 1_000_000)
    assert len(started) == 1
    if case in ("held", "dead"):
        locks = rt.files.glob(rt.team.dir, "mirror-*.lock")
        assert len(locks) == 1
        lock = locks[0]
        if case == "held":
            token = rt.files.lock(lock, timeout=0)
            assert token is not None
            logs.clear()
            rt.backup(st, 1_003_600)
            rt.backup(st, 1_003_601)
            assert len(started) == 1
            assert len([line for line in logs if "skip" in line.lower()]) == 1
            rt.backup(st, 1_007_200)
            assert len(started) == 1
            assert len([line for line in logs if "skip" in line.lower()]) == 2
            rt.files.unlock(token)
        else:
            rt.files.write(lock, "99999999")
            rt.backup(st, 1_003_600)
            assert len(started) == 2
            assert rt.files.read_text(lock).strip() == "101"
            token = rt.files.lock(lock, timeout=0)
            assert token is not None
            assert started[1].pass_fds == (rt.files.lock_descriptor(token),)
            rt.files.unlock(token)
    elif case == "state":
        assert st["_backup"]["started"] == 1_000_000
        assert "succeeded" not in st["_backup"]
        rt.files.write(rt.team.dir / "mirror-success.json", '{"started": 777, "succeeded": 888}')
        rt.backup(st, 1_003_600)
        assert st["_backup"]["started"] == 1_003_600
        assert st["_backup"]["succeeded"] == 888
    else:
        env = started[0].env
        assert env["CT_CHILD_S"] == child_s
        assert env["CT_BUDGET_S"] == "3600.0"
        assert env["CT_RECORD"] == str(rt.team.dir / "mirror-success.json")
        assert env["CT_FOLDER"] == str(rt.team.dir)
        assert env["PYTHONPATH"] == str(CT_HOME / "lib")


@pytest.mark.parametrize("save_push, target, times, remote, refs", [
    pytest.param(True, ("mirror", ""), (10 ** 6,), "", [], id="switched-once"),
    pytest.param(True, ("mirror", ""), (10 ** 6, 10 ** 6 + HOUR, 10 ** 6 + 2 * HOUR),
                 "", [], id="switched-three-ticks"),
    pytest.param(False, ("mirror", ""), (10 ** 6,), "mirror",
                 ["refs/heads/lane/a:refs/backup/lane/a"], id="not-switched"),
    pytest.param(False, ("", "local_only"), (10 ** 6,), "", [], id="local-only"),
    pytest.param(False, ("", "mirror_remote is none"), (10 ** 6,), "", [], id="no-mirror-remote"),
])
def test_backup_save_push(tmp_path, save_push, target, times, remote, refs):
    rt, started, logs = job(tmp_path, mirror_min=60, target=target, save_push=save_push)
    st = {}
    for now in times:
        rt.backup(st, now)
    if save_push:
        assert started == []
        assert len(logs) == 1
        assert "save-push" in logs[0] and "mirror" in logs[0]
        assert "_backup" not in st
    else:
        assert [(list(job.argv[3:]), job.env["CT_REMOTE"]) for job in started] == [(refs, remote)]
