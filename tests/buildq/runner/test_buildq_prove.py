# codechi:test zit
"""Detached Jin 2 jobs use one batch log range per process."""
import json

import pytest

from dan.buildq.runner.proof import log_offset, proof_fields
from dan.fakes.ccjin import Check
from dan.model.errors import LockStall
from dan.testing.buildq import child, locked


@pytest.fixture
def queued(world, ports):
    manifest = world.q.parent / "job.toml"
    ports.files.write_text(manifest, '[land]\njin = 2\nroot_files = ["jin.toml"]\n')
    ports.jin.pending = 0
    return world.put("T", env={"CODETEAM_MANIFEST": str(manifest), "PATH": "/team"},
                     test_flags=["--scope", "ignored"], command=["pytest"])


@pytest.mark.parametrize("count,passes,code,verdict,calls", [
    (0, True, 0, "PASS", 1), (1, True, 0, "PASS", 1), (1, False, 1, "FAIL", 1),
    (2, True, 0, "PASS", 2), (2, False, 1, "FAIL", 2), (3, True, 5, None, 2),
    pytest.param(0, True, 4, "REQUEUE", 1, id="exit-4-requeues-front"),
    pytest.param(0, True, 4, "BROKEN", 1, id="exit-4-twice-settles"),
])
def test_proof_job(queued, world, runner, ports, monkeypatch, count, passes, code, verdict, calls):
    if code == 4:
        ports.env["CODETEAM_BUILD_BUDGET"] = "1"
        runner.start(world.put("B", cost=1))
        monkeypatch.setattr(ports.jin, "prove", lambda *args, **kwargs: {"exit": 4})
        if verdict == "BROKEN":
            queued = queued | {"front": True}
            world.write(world.q / "T.json", queued)
        else:
            queued = queued | {"submitter": child(ports.proc, 0, 60), "guarantee": "team", "repeated": True}
            world.write(world.q / "T.json", queued)
    ports.jin.tests = {f"case{i}": Check((), lambda files: passes) for i in range(count)}
    ports.jin.pending = max(0, count - 1)
    world.write(queued["record"], {"result": "FAIL", "exit": 42})
    runner.start(queued)
    first = world.read("T")
    assert first["record_mtime"] is None and first["log_offset"] == 0
    call = ports.proc.processes[first["pid"]].invocation
    assert call.argv == ("ccjin", "prove", "--level", "zut", "--json") and call.cwd == queued["worktree"]
    assert call.new_session and call.env["CODETEAM_BUILDQ_TICKET"] == "T"
    assert call.env["PATH"] == "/team" and call.env["CODETEAM_SLOT_HELD"] == "1"
    if code == 4:
        runner.tick()
        job = world.read("T")
        if verdict == "REQUEUE":
            assert (job["state"], job["pid"], job["started"], job.get("front")) == ("queued", None, None, True)
            assert (job["submitter"], job["guarantee"], job["repeated"]) == (None, None, None)
        else:
            assert (job["state"], job["reason"]) == ("broken", "ccjin prove reported an error.")
        return
    runner.reconcile_run(first, {})
    for _ in range(calls - 1):
        second = world.read("T")
        assert second["repeated"] and second["log_offset"] > 0 and second["pid"] != first["pid"]
        runner.reconcile_run(second, {})
    job = world.read("T")
    assert job["exit"] == code and not job["env"] and not runner.children and not runner.exits
    assert len(ports.jin.calls) == calls
    assert not ports.files.exists(world.history)
    if verdict:
        assert (job["state"], job["result"]) == ("done", verdict)
        assert job["result_ids"] == [row[0] for row in ports.jin.results.values()]
    else:
        assert job["state"] == "broken" and "result_ids" not in job
        assert job["reason"] == (
            f"Work remains in {queued['worktree']}. Run ccjin prove --level <level> there until it no longer exits 5, "
            "then submit again."
        )


@pytest.mark.parametrize("code,refusal,reason", [
    (3, "Declare tests with # codechi:test zut", "Declare tests with # codechi:test zut"),
    (3, None, "ccjin prove refused the run."),
    (3, {"message": "bad tests", "files": ["a.py", "b.py"]}, "bad tests (files: a.py, b.py)"),
    (3, {"message": "bad tests"}, "bad tests"),
    (3, {"message": ""}, "ccjin prove refused the run."),
    (3, {"files": ["a.py"]}, "ccjin prove refused the run."),
    (4, "tracer unavailable", "tracer unavailable"),
    (4, None, "ccjin prove reported an error."),
    (4, {"message": "bad tests", "files": ["a.py", "b.py"]}, "bad tests (files: a.py, b.py)"),
    (4, {"message": "bad tests"}, "bad tests"),
    (4, {"message": ""}, "ccjin prove reported an error."),
    (4, {"message": "", "files": ["a.py"]}, "ccjin prove reported an error."),
    (8, None, "ccjin prove gave no exit of its own (exit 8)."),
    (-9, None, "ccjin prove gave no exit of its own (exit -9)."),
    ("unknown", None, "ccjin prove gave no exit of its own (exit unknown)."),
])
def test_broken_reasons(ports, tmp_path, code, refusal, reason):
    log = tmp_path / "job.log"
    ports.files.write_text(log, json.dumps({"refusal": refusal}))
    fields = proof_fields(ports.files, log, {}, code)
    assert fields["state"] == "broken" and fields["reason"] == reason and "result_ids" not in fields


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
    ports.env["CODETEAM_BUILDQ_LOCK_WAIT"] = "0"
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
    assert ("Work remains" if retry else "Q/.lock") in saved["reason"]
