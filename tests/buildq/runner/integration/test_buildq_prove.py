# codechi:test zit
"""Detached Jin 2 jobs use one batch log range per process."""
import json
from pathlib import Path

import pytest

from dan.adapters.ccjin import Ccjin
from dan.buildq.runner.job_jin import JobJin
from dan.buildq.runner.proof import log_offset, proof_fields
from dan.fakes.ccjin import Check
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.errors import LockStall
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.testing.buildq import locked


@pytest.fixture
def queued(world, ports):
    manifest = world.q.parent / "job.toml"
    ports.files.write_text(manifest, '[land]\njin = 2\nroot_files = ["jin.toml"]\n')
    ports.jin.pending = 0
    return world.put("T", env={env_name("CODETEAM_MANIFEST"): str(manifest), "PATH": "/team"},
                     test_flags=["--scope", "ignored"], command=["pytest"])


@pytest.mark.parametrize("count,passes,code,verdict", [
    pytest.param(0, True, 0, "PASS", id="no-rows-passes"), (1, True, 0, "PASS"), (1, False, 1, "FAIL"),
    (2, True, 0, "PASS"), (2, False, 1, "FAIL"),
    pytest.param(0, True, 4, "REQUEUE", id="exit-4-requeues-front"),
    pytest.param(0, True, 4, "CAP", id="fourth-exit-4-settles-with-refusal"),
    pytest.param(2, True, 5, None, id="second-exit-5-settles"),
])
def test_proof_job(queued, world, runner, ports, monkeypatch, count, passes, code, verdict):
    if code == 4:
        ports.env[env_name("CODETEAM_BUILD_BUDGET")] = "1"
        runner.start(world.put("B", cost=1))
        monkeypatch.setattr(ports.jin, "prove", lambda *args, **kwargs: {"exit": 4, "refusal": "has no test target"})
        if verdict == "CAP":
            world.write(world.q / "T.json", queued := queued | {"repeats": 3})
    ports.jin.tests = {f"case{i}": Check((), lambda files: passes) for i in range(count)}
    ports.jin.pending = count if code == 5 else max(0, count - 1)
    world.write(queued["record"], {"result": "FAIL", "exit": 42})
    runner.start(queued)
    first = world.read("T")
    assert first["record_mtime"] is None and first["log_offset"] == 0
    call = ports.proc.processes[first["pid"]].invocation
    assert call.argv == ("ccjin", "prove", "--level", "zut", "--json") and call.cwd == queued["worktree"]
    assert call.new_session and call.env[env_name("CODETEAM_BUILDQ_TICKET")] == "T"
    assert call.env["PATH"] == "/team" and call.env[env_name("CODETEAM_SLOT_HELD")] == "1"
    if code == 4:
        runner.tick()
        job = world.read("T")
        if verdict == "CAP":
            assert (job["state"], job["reason"], job["exit"], job["repeats"]) == ("broken", "has no test target", 4, 3)
            return
        assert (job["state"], job["pid"], job["started"], job.get("front"), job["repeats"]) == (
            "queued", None, None, True, 1)
        return
    runner.reconcile_run(first, {})
    for _ in range(1, count):
        second = world.read("T")
        assert second["repeated"] and second["log_offset"] > 0 and second["pid"] != first["pid"]
        assert second["state"] == "running"
        runner.reconcile_run(second, {})
    job = world.read("T")
    assert job.get("exit") == code and not job["env"] and not runner.children and not runner.exits
    assert job.get("repeats", 0) == {0: 0, 1: 0, 2: 1}[count]
    assert len(ports.jin.calls) == max(count, 1)
    assert not ports.files.exists(world.history)
    if verdict:
        assert (job["state"], job["result"]) == ("done", verdict)
        assert job["result_ids"] == [row[0] for row in ports.jin.results.values()]
    else:
        assert job["state"] == "broken" and job["reason"] == f"Work remains in {queued['worktree']}"
        assert "result_ids" not in job


@pytest.mark.parametrize("code,refusal,reason", [
    (3, {"message": "record first", "files": ["a", "b"]}, "record first (files: a, b)"),
    (4, "tracer unavailable", "tracer unavailable"), (3, {}, "ccjin prove refused"),
    (4, None, "ccjin prove reported an error"), (8, None, "exit 8"), (-9, None, "exit -9"),
    ("unknown", None, "exit unknown"),
])
def test_broken_reasons(ports, tmp_path, code, refusal, reason):
    log = tmp_path / "job.log"
    ports.files.write_text(log, json.dumps({"refusal": refusal}))
    fields = proof_fields(ports.files, log, {}, code)
    assert fields["state"] == "broken" and reason in fields["reason"] and "result_ids" not in fields


@pytest.mark.parametrize("body", [
    '{"exit":4,"answered":0,"ran":0,"tests":[]}', "", "garbage", "{}", '{"tests":[]}', '{"answered":0,"ran":1,"tests":[]}',
    '{"answered":false,"ran":0,"tests":[]}', '{"answered":0,"ran":1,"tests":[{}]}',
    '{"answered":1,"ran":0,"tests":[{"result_id":null}]}',
    '{"answered":0,"ran":0,"tests":[]}\n{}',
])
@pytest.mark.parametrize("code", [0, 1])
def test_invalid_or_previous_report(ports, tmp_path, body, code):
    log = tmp_path / "job.log"
    ports.files.write_text(log, '{"answered":1,"ran":0,"tests":[{"result_id":"old"}]}\n')
    job = {"log_offset": ports.files.info(log).size}
    ports.files.append(log, body)
    fields = proof_fields(ports.files, log, job, code)
    assert fields["state"] == "broken" and "no readable report" in fields["reason"]


def test_full_report_before_diagnostic(ports, tmp_path):
    log = tmp_path / "job.log"
    ids = [str(i) for i in range(4000)]
    report = dict(exit=0, inventory=len(ids), answered=0, ran=len(ids), remaining=0,
                  tests=[dict(test=i, result_id=i, outcome="pass", answered=False, disputed=False, seconds=0)
                         for i in ids], refusal=None, findings=[], feedback=[])
    ports.files.write_text(log, "starting\n" + json.dumps(report) + "\nlast warning\n")
    assert proof_fields(ports.files, log, {}, 0)["result_ids"] == ids


def test_log_stat_failure(ports, tmp_path):
    log = tmp_path / "job.log"
    assert log_offset(ports.files, log) == 0
    ports.files.read_only.add(tmp_path)
    with pytest.raises(OSError):
        log_offset(ports.files, log)


@pytest.mark.parametrize("retry", [False, True])
def test_offset_lock_stall(queued, world, runner, ports, retry):
    ports.env[env_name("CODETEAM_BUILDQ_LOCK_WAIT")] = "0"
    ports.jin.tests = dict.fromkeys(("first", "next"), Check((), lambda files: True))
    ports.jin.pending = 1
    if retry:
        runner.start(queued)
    else:
        runner.write("T", {"state": "running", "jin2": True})
    job = world.read("T")
    with locked(ports.files, world.q / ".lock"), pytest.raises(LockStall):
        if retry:
            runner.reconcile_run(job, {})
        else:
            runner.start_child(job)
    runner.settle_stall()
    saved = world.read("T")
    assert saved["state"] == "broken" and "result_ids" not in saved
    assert len(ports.jin.calls) == int(retry)
    if retry:
        assert saved["reason"] == f"Work remains in {queued['worktree']}"
    else:
        assert "Q/.lock" in saved["reason"]


@pytest.mark.parametrize("env,runner_path,expected", [
    ({"ZONE_CCJIN": "/explicit/ccjin", "PATH": "/job/bin"}, "/runner/bin", "/explicit/ccjin"),
    ({"PATH": "/slot/bin:/job/bin"}, "/runner/bin", "/job/bin/ccjin"),
    ({"PATH": "/empty"}, "/runner/bin", "/runner/bin/ccjin"),
    ({"PATH": "/empty"}, "/missing", "ccjin"),
])
def test_job_jin_start_prove(ports, tmp_path, env, runner_path, expected):
    for binary in ("/explicit/ccjin", "/slot/bin/ccjin", "/job/bin/ccjin", "/runner/bin/ccjin"):
        ports.files.ensure_folder(Path(binary).parent)
        body = 'exec "$(dirname "$0")/codeteam-slot" ccjin "$@"' if binary == "/slot/bin/ccjin" else "#!/bin/sh\n"
        ports.files.write_text(binary, body, mode=0o755)
    ports.env["PATH"] = runner_path
    proc = FakeProc(FakeClock())
    for binary in ("/explicit/ccjin", "/slot/bin/ccjin", "/job/bin/ccjin", "/runner/bin/ccjin", "ccjin"):
        proc.programs[binary] = lambda invocation: (0, Result(0))
    pid = JobJin(ports, lambda binary: Ccjin(proc, binary)).start_prove(
        tmp_path, level="zut", env=env, log=str(tmp_path / "job.log"), nice=5)
    invocation = proc.processes[pid].invocation
    assert invocation.argv[0] == expected
    assert invocation.env["PATH"] == env["PATH"]
