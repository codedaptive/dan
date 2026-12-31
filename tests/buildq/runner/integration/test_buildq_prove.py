# codechi:test zit
"""Detached Jin 2 jobs use one batch log range per process."""
import json
from pathlib import Path

import pytest

from dan.adapters.ccjin import Ccjin
from dan.buildq.runner.constants import JOB_RAISES
from dan.buildq.runner.job_jin import JobJin
from dan.buildq.runner.proof import log_offset, proof_fields
from dan.fakes.ccjin import Check
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.errors import LockStall
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.testing.buildq import locked


@pytest.fixture
def queued(world, ports):
    manifest = world.q.parent / "job.toml"
    ports.files.write_text(manifest, '[land]\njin = 2\n')
    ports.jin.pending = 0
    return world.put("T", env={env_name("CODETEAM_MANIFEST"): str(manifest), "PATH": "/team"},
                     test_flags=["--scope", "ignored"], command=["pytest"])


@pytest.fixture
def queued_without_jin(world, ports):
    manifest = world.q.parent / "job.toml"
    ports.files.write_text(manifest, '[land]\njin = 0\n')
    return world.put("T", env={env_name("CODETEAM_MANIFEST"): str(manifest)}, command=["pytest"])


def test_run_keeps_jin_off_when_manifest_changes(queued_without_jin, world, runner, ports):
    ports.proc.programs["zone-tool"] = lambda call: (0, Result(5))
    runner.start(queued_without_jin)
    first = world.read("T")
    assert first.get("jin2") is False
    manifest = Path(queued_without_jin["env"][env_name("CODETEAM_MANIFEST")])
    ports.files.write_text(manifest, '[land]\njin = 2\n')
    world.write(queued_without_jin["record"], {"result": "FAIL", "exit": 23})
    runner.reconcile_run(first, {})
    job = world.read("T")
    assert (job["state"], job["result"], job["exit"]) == ("done", "FAIL", 23)
    assert job.get("repeats", 0) == 0 and not job.get("repeated")
    assert len([p for p in ports.proc.processes.values() if p.invocation.argv[0] == "zone-tool"]) == 1
    assert ports.jin.calls == []


@pytest.mark.parametrize("count,passes,code,verdict,clear_worktree", [
    pytest.param(0, True, 0, "PASS", False, id="no-rows-passes"),
    pytest.param(1, True, 0, "PASS", False, id="1-True-0-PASS"),
    pytest.param(1, False, 1, "FAIL", False, id="1-False-1-FAIL"),
    pytest.param(2, True, 0, "PASS", False, id="2-True-0-PASS"),
    pytest.param(2, False, 1, "FAIL", False, id="2-False-1-FAIL"),
    pytest.param(0, True, 4, None, False, id="exit-4-settles-broken-for-creator"),
    pytest.param(0, True, 4, None, True, id="exit-4-no-worktree"),
    pytest.param(2, True, 5, None, False, id="second-exit-5-settles"),
])
def test_proof_job(queued, world, runner, ports, monkeypatch, count, passes, code, verdict, clear_worktree):
    if code == 4:
        ports.env[env_name("CODETEAM_BUILD_BUDGET")] = "1"
        runner.start(world.put("B", cost=1))
        monkeypatch.setattr(ports.jin, "prove", lambda *args, **kwargs: {"exit": 4, "refusal": "has no test target"})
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
        if clear_worktree:
            world.write(world.q / "T.json", first | {"worktree": None})
        runner.tick()
        job = world.read("T")
        assert (job["state"], job["exit"], job["reason"]) == (
            "broken", 4, "ccjin prove exited 4: Jin's setup needs creator")
        assert not job.get("front") and job.get("repeats", 0) == 0
        lines = ports.files.read_text(fault_log_path(ports.home)).splitlines()
        assert len(lines) == 1 and "ccjin prove exited 4: Jin's setup needs creator" in lines[0]
        if clear_worktree:
            assert json.loads(lines[0])["folder"] == str(ports.cwd)
        return
    runner.reconcile_run(first, {})
    for _ in range(1, count):
        second = world.read("T")
        assert second["repeated"] and second["log_offset"] > 0 and second["pid"] != first["pid"]
        assert second["state"] == "running"
        assert first["operation_id"] and second["operation_id"] == first["operation_id"]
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
    if count == 1:
        runner.start(world.put("U", env=queued["env"], worktree=queued["worktree"], command=["pytest"]))
        assert world.read("U")["operation_id"] != first["operation_id"]


@pytest.mark.parametrize("failure", ["stall", "raise"])
def test_exit4_failure_settles_for_creator(queued, world, runner, ports, monkeypatch, failure):
    monkeypatch.setattr(ports.jin, "prove", lambda *args, **kwargs: {"exit": 4, "refusal": "has no test target"})
    runner.start(queued)
    job = world.read("T")
    if failure == "stall":
        ports.env[env_name("CODETEAM_BUILDQ_LOCK_WAIT")] = "0"
        with locked(ports.files, world.q / ".lock"), pytest.raises(LockStall):
            runner.write("T", {"hold": "waiting"}, expect="running")
        runner.settle_stall()
    else:
        for _ in range(JOB_RAISES):
            runner.new_decision()
            runner.guarded(job, lambda j: int("bad"))
    saved = world.read("T")
    assert (saved["state"], saved["exit"], saved["reason"]) == (
        "broken", 4, "ccjin prove exited 4: Jin's setup needs creator")
    path = fault_log_path(ports.home)
    assert ports.files.exists(path)
    lines = ports.files.read_text(path).splitlines()
    assert len(lines) == 1 and "ccjin prove exited 4: Jin's setup needs creator" in lines[0]
    assert json.loads(lines[0])["tool"] == "ccjin"


@pytest.mark.parametrize("state,code,repeated", [
    pytest.param("done", 4, False, id="done-exit4"),
    pytest.param("broken", 0, False, id="broken-exit0"),
    pytest.param("broken", 5, True, id="broken-repeat-exit5"),
])
def test_exit4_stale_snapshot_does_not_log_fault(queued, world, runner, ports, monkeypatch, state, code, repeated):
    if code == 4:
        monkeypatch.setattr(ports.jin, "prove", lambda *args, **kwargs: {"exit": 4, "refusal": "has no test target"})
    ports.jin.pending = int(code == 5)
    runner.start(queued)
    job = world.read("T") | {"repeated": repeated}
    reason = "ccjin prove exited 4: Jin's setup needs creator" if state == "broken" else "already settled"
    settled = job | {"state": state, "exit": 4 if state == "broken" else 0, "reason": reason}
    world.write(world.q / "T.json", settled)
    path = fault_log_path(ports.home)
    if state == "broken":
        ports.files.ensure_folder(path.parent)
        ports.files.write_text(path, json.dumps({"reason": reason}) + "\n")
    runner.reconcile_run(job, {})
    assert world.read("T") == settled
    assert not ports.files.exists(world.history)
    assert (ports.files.read_text(path).splitlines() if ports.files.exists(path) else []) == (
        [json.dumps({"reason": reason})] if state == "broken" else [])


def test_broken_job_child_is_collected_after_exit(queued, world, runner, ports):
    runner.start(queued)
    job = world.read("T")
    ports.proc.processes[job["pid"]].ends = ports.clock.monotonic() + 60
    settled = job | {"state": "broken", "exit": 4, "reason": "ccjin prove exited 4: Jin's setup needs creator",
                     "finished": ports.clock.now()}
    world.write(world.q / "T.json", settled)
    runner.tick()
    assert "T" in runner.children
    assert world.read("T") == settled
    ports.clock.sleep(60)
    runner.tick()
    assert "T" not in runner.children and "T" not in runner.exits
    assert world.read("T") == settled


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
    from dan.adapters.ting_sync import TingSync

    for binary in ("/explicit/ccjin", "/slot/bin/ccjin", "/job/bin/ccjin", "/runner/bin/ccjin"):
        ports.files.ensure_folder(Path(binary).parent)
        body = 'exec "$(dirname "$0")/codeteam-slot" ccjin "$@"' if binary == "/slot/bin/ccjin" else "#!/bin/sh\n"
        ports.files.write_text(binary, body, mode=0o755)
    ports.env["PATH"] = runner_path
    proc = FakeProc(FakeClock())
    calls = []
    for binary in ("/explicit/ccjin", "/slot/bin/ccjin", "/job/bin/ccjin", "/runner/bin/ccjin", "ccjin", "ccting"):
        proc.programs[binary] = lambda invocation: (calls.append(invocation) or 0, Result(0))
    ports.ting_sync = lambda operation_id: TingSync(proc, operation_id=operation_id)
    pid = JobJin(ports, lambda binary, *, sync: Ccjin(proc, binary, sync=sync)).start_prove(
        tmp_path, level="zut", env=env, log=str(tmp_path / "job.log"), nice=5)
    invocation = proc.processes[pid].invocation
    assert invocation.argv[0] == expected
    assert invocation.env["PATH"] == env["PATH"]
    assert [call.argv[0] for call in calls] == ["ccting", expected]
    assert all(call.cwd == str(tmp_path) for call in calls)
