# codechi:test zit
import json
import sys
from contextlib import contextmanager

import pytest
from dan.model.errors import LockStall, ProcessError
from dan.model.job_claim import JobClaim
from dan.model.process import Result
from dan.paths.env_name import env_name
import dan.zone.update_job as update_job_mod
from dan.zone.claim_fallback import claim_fallback
from dan.zone.cmd_job_cancel import cmd_job_cancel
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.job_claim_marker import job_claim_marker
from dan.zone.run_here import fallback_child, run_here


TICKET = "20990101-000000-abcdef"
UPDATE = (f"update job {TICKET}", "the job is left as it was")


def _stalled(stalls):
    @contextmanager
    def lock(ports, q, ticket=None):
        stalls.append(1)
        raise LockStall(TICKET, 30)
        yield
    return lock


def _job(p, state):
    p.files.ensure_folder(p.queue)
    job = {"ticket": TICKET, "kind": "run", "class": "dev", "state": state,
           "submitted": p.clock.now(), "key": "", "command": ["probe"],
           "worktree": str(p.files.resolve(p.cwd / "job-tree")), "test_flags": [],
           "record": str(p.cwd / "record"), "fallback": state == "running"}
    path = p.queue / f"{TICKET}.json"
    p.files.write_atomic(path, json.dumps(job))
    return path


def _record_faults(p):
    calls = []

    def recorder(ports, error, *, tool, purpose, outcome, job=None):
        calls.append({"ports": ports, "error": error, "tool": tool,
                      "purpose": purpose, "outcome": outcome, "job": job})

    p.rules.lock_wait_fault = recorder
    return calls


def _assert_faults(p, calls, stalls, expected):
    assert len(calls) == len(stalls)
    for call in calls:
        assert call["ports"].rules is p.rules
        assert isinstance(call["error"], LockStall)
        assert call["tool"] == "zone-tool"
        assert any((call["purpose"] == purpose if purpose == UPDATE[0] else purpose in call["purpose"])
                   and outcome == call["outcome"] for purpose, outcome in expected)
    if expected:
        purpose, outcome = expected[0]
        assert any(purpose in call["purpose"] and call["outcome"] == outcome for call in calls)


@pytest.mark.parametrize("state", [pytest.param("queued", id="update-leaves-job-unchanged")])
def test_update_job_lock_stall(zone_ports, state):
    p = zone_ports
    calls, stalls = _record_faults(p), []
    path = _job(p, state)
    before = p.files.read_text(path)
    p.rules.queue_lock = _stalled(stalls)
    result = update_job_mod.update_job(p.queue, TICKET, when="queued", state="running", ports=p)
    assert result is update_job_mod.STALLED
    assert not result
    assert p.files.read_text(path) == before
    assert len(stalls) == 1
    _assert_faults(p, calls, stalls, [UPDATE])


@pytest.mark.parametrize("state", [pytest.param("queued", id="claim-leaves-job-queued")])
def test_claim_fallback_lock_stall(zone_ports, state):
    p = zone_ports
    calls, stalls = _record_faults(p), []
    path = _job(p, state)
    before = p.files.read_text(path)
    p.rules.queue_lock = _stalled(stalls)
    assert claim_fallback(p.queue, TICKET, "runner unavailable", p.cwd / "record", ports=p) is True
    assert p.files.read_text(path) == before
    assert len(stalls) == 1
    _assert_faults(p, calls, stalls, [("claim job", "the job stays queued and the test runs here")])


@pytest.mark.parametrize("case", [
    pytest.param("ticket", id="queued-ticket-stalls"),
    pytest.param("worktree", id="queued-worktree-stalls"),
    pytest.param("running", id="running-stop-write-stalls"),
])
def test_cmd_job_cancel_lock_stall(zone_ports, capsys, case):
    p = zone_ports
    calls, stalls = _record_faults(p), []
    path = _job(p, "running" if case == "running" else "queued")
    before = p.files.read_text(path)
    original = p.rules.queue_lock
    stall = _stalled(stalls)
    attempts = []

    @contextmanager
    def lock(ports, q, ticket=None):
        attempts.append(1)
        with (original(ports, q, ticket) if case == "running" and len(attempts) == 1 else stall(ports, q, ticket)):
            yield

    p.rules.queue_lock = lock
    args = ["--worktree", "job-tree"] if case == "worktree" else [TICKET]
    result = cmd_job_cancel(args, ports=p)
    out = capsys.readouterr().out
    assert result == 7
    assert out == f"{TICKET}: the cancel could not be recorded (the queue lock could not be taken); left as it is\n"
    assert "cancelled" not in out and "not queued" not in out
    assert p.files.read_text(path) == before
    assert len(stalls) == 1
    _assert_faults(p, calls, stalls, [UPDATE])


@pytest.mark.parametrize("case", [
    pytest.param("spawn", id="spawn-fails-broken-write-stalls"),
    pytest.param("settle", id="child-fails-settle-stalls"),
    pytest.param("cancel-race", id="cancel-between-settle-read-and-write"),
    pytest.param("cancel-race-jin", id="cancel-between-settle-read-and-write-jin"),
])
def test_run_here_lock_stall(zone_ports, capsys, case):
    p = zone_ports
    calls, stalls = _record_faults(p), []
    path = _job(p, "running")
    before = p.files.read_text(path)
    child_ran = pid_recorded = cancelled = False
    state_at_cancel = None

    def child(call):
        nonlocal child_ran
        child_ran = True
        p.files.append(p.queue / f"{TICKET}.log", "child output\n")
        return 1, Result(1 if case == "settle" else 0)

    p.proc.programs[sys.executable] = child
    if case == "cancel-race-jin":
        manifest = p.cwd / "team.toml"
        p.files.write_atomic(manifest, '[land]\njin = 2\nroot_files = ["jin.toml"]\n')
        p.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    if case in ("cancel-race", "cancel-race-jin"):
        original_lock = p.rules.queue_lock

        @contextmanager
        def lock(ports, q, ticket=None):
            nonlocal pid_recorded, cancelled, state_at_cancel
            if child_ran and pid_recorded and not cancelled:
                job = json.loads(p.files.read_text(path))
                state_at_cancel = job["state"]
                job.update(stopped=p.clock.monotonic(), reason="cancelled")
                p.files.write_atomic(path, json.dumps(job))
                cancelled = True
            pid_recorded = True
            with original_lock(ports, q, ticket):
                yield

        p.rules.queue_lock = lock
    if case in ("spawn", "settle"):
        p.rules.queue_lock = _stalled(stalls)
    if case == "spawn":
        def fail_start(*args, **kwargs):
            raise ProcessError("cannot start")
        p.proc.start_job = fail_start
    result = run_here(p.queue, TICKET, "runner unavailable", ["--", "probe"], ports=p)
    out, err = capsys.readouterr()
    assert result == {"spawn": 2, "settle": 1, "cancel-race": 0, "cancel-race-jin": 0}[case]
    assert "Traceback" not in out + err
    if case in ("spawn", "settle"):
        assert p.files.read_text(path) == before
        assert stalls
        _assert_faults(p, calls, stalls, [UPDATE])
    else:
        job = json.loads(p.files.read_text(path))
        assert job["state"] == "broken" and job["reason"] == "cancelled"
        _assert_faults(p, calls, stalls, [])
    if case in ("cancel-race", "cancel-race-jin"):
        assert cancelled and state_at_cancel == "running"
        assert "result" not in job
        assert any(line.startswith("zone-test: BROKEN") for line in out.splitlines())
        assert not any(line.startswith("zone-test: PASS") for line in out.splitlines())
    if case == "settle":
        assert "child output" in out
        assert not any(line.startswith("zone-test:") for line in out.splitlines())


@pytest.mark.parametrize("case", [
    pytest.param("stall", id="child-returns-test-exit-after-settle-stall"),
    pytest.param("cancelled", id="child-cancelled-during-run-stays-broken"),
])
def test_fallback_child_lock_stall(runner, capsys, case):
    p = runner.p
    calls, stalls = _record_faults(p), []
    path = _job(p, "running")
    marker = job_claim_marker(p.queue, TICKET)
    p.files.write(marker, JobClaim(42, "fake-host", p.clock.now()).format())

    def probe(call):
        if case == "stall":
            p.rules.queue_lock = _stalled(stalls)
        else:
            assert cmd_job_cancel([TICKET], ports=p) == 0
        return 0, Result(1)

    p.proc.programs["probe"] = probe
    assert fallback_child(str(p.queue), TICKET, ["--", "probe"], ports=p) == 1
    assert "Traceback" not in capsys.readouterr().err
    if case == "stall":
        assert stalls
        assert p.files.exists(marker)
        _assert_faults(p, calls, stalls, [UPDATE])
    else:
        job = json.loads(p.files.read_text(path))
        assert job["state"] == "broken" and job["reason"] == "cancelled"
        _assert_faults(p, calls, stalls, [])


@pytest.mark.parametrize("case,expected,pairs", [
    pytest.param("clear", 4, [("clear the submitter", "the job keeps its submitter")],
                 id="clear-submitter-preserves-wait-exit"),
    pytest.param("claim", 0, [("claim job", "the job stays queued and the test runs here"),
                             ("update job", "the job is left as it was")], id="claim-stall-runs-test-here"),
    pytest.param("enqueue", 0, [("queue the job", "the test runs here without a job")],
                 id="enqueue-stall-runs-test-here"),
    pytest.param("slot-refuses", 7, [("queue the job", "the test runs here without a job")],
                 id="enqueue-stall-slot-refusal"),
])
def test_cmd_job_submit_lock_stall(runner, case, expected, pairs):
    p = runner.p
    calls, stalls = _record_faults(p), []
    stall = _stalled(stalls)
    if case in ("clear", "claim"):
        p.files.ensure_folder(p.queue)
        if case == "clear":
            runner.save({"ticket": "busy", "kind": "run", "class": "dev", "state": "running",
                         "submitted": p.clock.now(), "key": "other", "command": ["other"],
                         "worktree": str(p.cwd), "test_flags": [], "record": str(p.cwd / "busy-record"),
                         "pid": None})
        p.files.lock(p.queue / ".runner.lock")
        runner.beat(1000)
        original = p.rules.queue_lock
        deadline = p.clock.now() + 1
        ready = False

        @contextmanager
        def lock(ports, q, ticket=None):
            nonlocal ready
            if ready:
                with stall(ports, q, ticket):
                    yield
            else:
                with original(ports, q, ticket):
                    yield
                ready = case == "claim" or p.clock.now() >= deadline

        p.rules.queue_lock = lock
        result = runner.repo.run(cmd_job_submit, "--wait", "1", "--", "true")
    else:
        p.rules.queue_lock = stall
        if case == "slot-refuses":
            slot = p.which("codeteam-slot", path=p.env.get("PATH", ""))
            p.proc.programs[slot] = lambda call: (0, Result(7, stderr=b"codeteam-slot: queue unavailable\n"))
        result = runner.repo.run(cmd_job_submit, "--wait", "0", "--", "true")
    assert result.returncode == expected
    assert "Traceback" not in result.stderr
    assert stalls
    _assert_faults(p, calls, stalls, pairs)
