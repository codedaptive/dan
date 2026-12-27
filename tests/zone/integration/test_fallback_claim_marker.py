# codechi:test zit
import json
import sys
from contextlib import contextmanager
from io import StringIO
from contextlib import redirect_stdout

import pytest
from dan.failures.parse_fault_line import parse_fault_line
from dan.paths.fault_log import fault_log_path
from dan.model.errors import LockStall, ProcessError
from dan.model.job_claim import JobClaim
from dan.model.process import Result
from dan.zone.claim_fallback import claim_fallback
from dan.zone.cmd_job_cancel import cmd_job_cancel
from dan.zone.job_claim_marker import job_claim_marker
from dan.zone.run_fallback import run_fallback
from dan.zone.run_here import fallback_child, run_here
from dan.zone.update_job import update_job


TICKET = "20990101-000000-abcdef"


def _job(p, state="queued", ticket=TICKET):
    p.files.ensure_folder(p.queue)
    job = {"ticket": ticket, "kind": "run", "class": "dev", "state": state,
           "submitted": p.clock.now(), "key": "", "command": ["probe"],
           "worktree": str(p.files.resolve(p.cwd / "job-tree")), "test_flags": [],
           "record": str(p.cwd / "record"), "fallback": state == "running"}
    path = p.queue / f"{ticket}.json"
    p.files.write_atomic(path, json.dumps(job))
    return path


def _stall(p):
    @contextmanager
    def lock(ports, q, ticket=None):
        raise LockStall(TICKET, 30)
        yield

    p.rules.queue_lock = lock
    p.rules.lock_wait_fault = lambda *args, **kwargs: None


@pytest.mark.parametrize("case", [
    pytest.param("free", id="free"),
    pytest.param("stalled", id="stalled"),
    pytest.param("running", id="runner-took-job"),
    pytest.param("busy", id="busy-tree"),
    pytest.param("denied", id="marker-permission-denied"),
])
def test_claim_fallback_marker(zone_ports, case):
    p = zone_ports
    path = _job(p, "running" if case == "running" else "queued")
    marker = job_claim_marker(p.queue, TICKET)
    if case == "busy":
        _job(p, "running", "other")
    if case == "stalled":
        _stall(p)
    if case == "denied":
        def denied(*args, **kwargs):
            raise PermissionError(13, "denied")
        p.files.create_exclusive = denied
    before = p.files.read_bytes(path)
    now = p.clock.now()
    result = claim_fallback(p.queue, TICKET, "runner unavailable", p.cwd / "record", ports=p)
    if case in ("free", "stalled"):
        assert result is True
        assert p.files.exists(marker)
        assert JobClaim.parse(p.files.read_text(marker)) == JobClaim(42, "fake-host", now)
        if case == "stalled":
            assert p.files.read_bytes(path) == before
    elif case == "denied":
        assert result is True
        job = json.loads(p.files.read_text(path))
        assert job["state"] == "running" and job["fallback"] is True
        assert not p.files.exists(marker)
        faults = [parse_fault_line(line) for line in p.files.read_text(fault_log_path(p.home)).splitlines()]
        assert len(faults) == 1 and faults[0] is not None
        assert faults[0].tool == "zone-tool" and "denied" in faults[0].reason
    else:
        assert result is (False if case == "running" else None)
        assert not p.files.exists(marker)


@pytest.mark.parametrize("holder,stalled", [
    pytest.param('{"pid": 91, "host": "other", "time": 123}', False, id="valid-free"),
    pytest.param("", False, id="empty-free"),
    pytest.param("not json", False, id="invalid-free"),
    pytest.param('{"pid": 91, "host": "other", "time": 123}', True, id="valid-stalled"),
    pytest.param("", True, id="empty-stalled"),
    pytest.param("not json", True, id="invalid-stalled"),
])
def test_run_fallback_lost_claim(zone_ports, holder, stalled):
    p = zone_ports
    path = _job(p)
    marker = job_claim_marker(p.queue, TICKET)
    p.files.write(marker, holder)
    before = p.files.read_bytes(path)
    ran = []

    def child(call):
        ran.append(True)
        return 0, Result(0)

    p.proc.programs[sys.executable] = child
    if stalled:
        _stall(p)
    result = run_fallback(p.queue, TICKET, "runner unavailable", p.cwd / "record",
                          ["--", "probe"], None, None, ports=p)
    assert result is None
    assert not ran
    assert p.files.read_bytes(path) == before
    assert p.files.read_text(marker) == holder
    assert claim_fallback(p.queue, TICKET, "runner unavailable", p.cwd / "record", ports=p) is False
    assert p.files.read_bytes(path) == before
    assert p.files.read_text(marker) == holder


@pytest.mark.parametrize("point", [pytest.param("spawn", id="spawn"), pytest.param("child", id="child")])
def test_fallback_marker_pid(runner, live_zone_pid, point):
    p = runner.p
    _job(p, "running")
    marker = job_claim_marker(p.queue, TICKET)
    p.files.write(marker, JobClaim(91, "fake-host", p.clock.now()).format())
    snapshots = []
    if point == "spawn":
        def capture():
            pid = next(pid for pid, process in p.proc.processes.items()
                       if process.invocation.argv[3:4] == (sys.executable,))
            snapshots.append((JobClaim.parse(p.files.read_text(marker)) if p.files.exists(marker) else None, pid))

        def child(call):
            p.clock.call_later(0.1, capture)
            return 1, Result(0)

        p.proc.programs[sys.executable] = child
        assert run_here(p.queue, TICKET, "runner unavailable", ["--", "probe"], ports=p) == 0
    else:
        def probe(call):
            snapshots.append((JobClaim.parse(p.files.read_text(marker)) if p.files.exists(marker) else None, 42))
            return 0, Result(0)

        p.proc.programs["probe"] = probe
        assert fallback_child(str(p.queue), TICKET, ["--", "probe"], ports=p) == 0
    assert len(snapshots) == 1
    claim, pid = snapshots[0]
    assert claim is not None
    assert claim.pid == pid
    assert claim.host == "fake-host"


@pytest.mark.parametrize("rc,settle_stalls", [
    pytest.param(0, False, id="pass"),
    pytest.param(1, False, id="fail"),
    pytest.param(0, True, id="settle-stalls"),
])
def test_run_here_after_claim_stall(zone_ports, rc, settle_stalls):
    p = zone_ports
    path = _job(p)
    marker = job_claim_marker(p.queue, TICKET)
    original = p.rules.queue_lock
    _stall(p)
    assert claim_fallback(p.queue, TICKET, "runner unavailable", p.cwd / "record", ports=p) is True
    before = p.files.read_bytes(path)
    claimed = p.files.exists(marker)
    p.rules.queue_lock = original

    def child(call):
        if settle_stalls:
            _stall(p)
        return 1, Result(rc)

    p.proc.programs[sys.executable] = child
    assert run_here(p.queue, TICKET, "runner unavailable", ["--", "probe"], ports=p) == rc
    assert claimed
    job = json.loads(p.files.read_text(path))
    if settle_stalls:
        assert p.files.read_bytes(path) == before
        assert p.files.exists(marker)
    else:
        assert job["state"] == "done"
        assert job["exit"] == rc
        assert not p.files.exists(marker)


@pytest.mark.parametrize("case", [
    pytest.param("done", id="done"),
    pytest.param("cancelled", id="already-broken"),
    pytest.param("spawn", id="spawn-fails"),
])
def test_run_here_removes_marker(zone_ports, case):
    p = zone_ports
    path = _job(p, "running")
    marker = job_claim_marker(p.queue, TICKET)
    p.files.write(marker, JobClaim(42, "fake-host", p.clock.now()).format())

    def child(call):
        if case == "cancelled":
            with redirect_stdout(StringIO()):
                assert cmd_job_cancel([TICKET], ports=p) == 0
        return 1, Result(0)

    def fail_start(*args, **kwargs):
        raise ProcessError("cannot start")

    p.proc.programs[sys.executable] = child
    if case == "spawn":
        p.proc.start_job = fail_start
    assert run_here(p.queue, TICKET, "runner unavailable", ["--", "probe"], ports=p) == (2 if case == "spawn" else 0)
    job = json.loads(p.files.read_text(path))
    if case == "done":
        assert job["state"] == "done"
    if case == "cancelled":
        assert job["state"] == "broken" and job["reason"] == "cancelled"
    assert not p.files.exists(marker)


def test_cancel_claim_changes_under_lock(zone_ports, capsys):
    p = zone_ports
    path = _job(p)
    p.files.write(job_claim_marker(p.queue, TICKET), JobClaim(42, "fake-host", p.clock.now()).format())
    original = p.rules.queue_lock
    attempts = []

    @contextmanager
    def lock(ports, q, ticket=None):
        attempts.append(1)
        if len(attempts) == 2:
            job = json.loads(p.files.read_text(path))
            job.update(state="running", fallback=True)
            p.rules.store_job(p, q, TICKET, job)
        with original(ports, q, ticket):
            yield

    p.rules.queue_lock = lock
    assert cmd_job_cancel([TICKET], ports=p) == 0
    output = capsys.readouterr().out
    assert "stopping" in output and "no signal sent" in output
    job = json.loads(p.files.read_text(path))
    assert job.get("stopped") is not None and job["reason"] == "cancelled"


@pytest.mark.parametrize("by", ["ticket", "worktree"])
def test_cancel_queued_claim(zone_ports, capsys, by):
    p = zone_ports
    path = _job(p)
    p.proc.programs["probe"] = lambda call: (3600, Result(0))
    pid = p.proc.spawn_detached(["probe"])
    job = json.loads(p.files.read_text(path))
    job.update(pid=pid, started=p.clock.now())
    p.rules.store_job(p, p.queue, TICKET, job)
    marker = job_claim_marker(p.queue, TICKET)
    p.files.write(marker, JobClaim(42, "fake-host", p.clock.now()).format())
    args = [TICKET] if by == "ticket" else ["--worktree", job["worktree"]]

    assert cmd_job_cancel(args, ports=p) == 0
    assert capsys.readouterr().out == (
        f"{TICKET}: cancelled (it held a claim; a run here, if one started, stops itself)\n"
    )
    job = json.loads(p.files.read_text(path))
    assert job["state"] == "broken"
    assert job["reason"] == "cancelled"
    assert job["exit"] == "unknown"
    assert job["exit_reason"] == "cancelled"
    assert job.get("finished") is not None
    assert job.get("stopped") is not None
    assert p.proc.processes[pid].exit_signal is None
    assert p.files.exists(marker)
    assert update_job(p.queue, TICKET, when="queued", state="running", ports=p) is None
    assert json.loads(p.files.read_text(path))["state"] == "broken"


@pytest.mark.parametrize("holder", [
    pytest.param('{"pid": 42, "host": "fake-host", "time": 123}', id="valid"),
    pytest.param("", id="empty"),
    pytest.param("not json", id="invalid"),
])
def test_cancel_during_fallback_run(zone_ports, capsys, holder):
    p = zone_ports
    path = _job(p)
    marker = job_claim_marker(p.queue, TICKET)
    original = p.rules.queue_lock
    _stall(p)
    assert claim_fallback(p.queue, TICKET, "runner unavailable", p.cwd / "record", ports=p) is True
    claimed = p.files.exists(marker)
    p.rules.queue_lock = original
    p.files.write(marker, holder)
    snapshots = []

    def cancel():
        p.files.write(marker, holder)
        out = StringIO()
        with redirect_stdout(out):
            rc = cmd_job_cancel([TICKET], ports=p)
        snapshots.append((rc, out.getvalue(), json.loads(p.files.read_text(path))))

    def child(call):
        p.clock.call_later(0.1, cancel)
        return 1, Result(0)

    p.proc.programs[sys.executable] = child
    assert run_here(p.queue, TICKET, "runner unavailable", ["--", "probe"], ports=p) == 0
    output = capsys.readouterr().out.splitlines()
    assert len(snapshots) == 1
    rc, line, during = snapshots[0]
    assert rc == 0
    assert line == f"{TICKET}: cancelled (it held a claim; a run here, if one started, stops itself)\n"
    assert during["state"] == "broken"
    assert type(during.get("stopped")) in (int, float)
    assert during["reason"] == "cancelled"
    assert during["exit"] == "unknown"
    job = json.loads(p.files.read_text(path))
    assert job["state"] == "broken" and job["reason"] == "cancelled"
    assert "result" not in job
    assert any(line.startswith("zone-test: BROKEN") for line in output)
    assert not any(line.startswith("zone-test: PASS") for line in output)
    assert claimed
    assert not p.files.exists(marker)
