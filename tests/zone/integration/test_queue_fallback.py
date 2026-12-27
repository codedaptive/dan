# codechi:test zit
"""Record answers, fallback ownership and runner transitions."""
import json
from contextlib import contextmanager

import pytest
from dan.model.errors import LockStall
from dan.model.job_claim import JobClaim
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.zone.claim_fallback import claim_fallback
from dan.zone.cmd_covered import cmd_covered
from dan.zone.cmd_job_cancel import cmd_job_cancel
from dan.zone.cmd_job_status import cmd_job_status
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.cmd_test_run import cmd_test
from dan.zone.job_claim_marker import job_claim_marker


@pytest.mark.parametrize("mode,code", [("missing", 5), ("stale", 7), ("no-beat", 9), ("hang", 8)])
def test_fallback_ownership(runner, mode, code, monkeypatch):
    p = runner.p
    claimed = []

    def child(call):
        claimed.append(runner.jobs())
        return 0, Result(int(call.argv[1]), b"here\n")

    p.proc.programs["child"] = child
    if mode == "missing":
        p.env[env_name("CODETEAM_BUILDQ_LAUNCH")] = "/nonexistent"
    elif mode == "hang":
        read = p.files.read_text
        beats = []

        def heartbeat(path, **kwargs):
            text = read(path, **kwargs)
            if path == runner.state:
                beats.append(json.loads(text)["beat"])
                if len(beats) == 1:
                    runner.beat(1000)
            return text

        monkeypatch.setattr(p.files, "read_text", heartbeat)
    else:
        p.files.ensure_folder(p.queue)
        if mode == "no-beat":
            p.files.write_atomic(p.queue / ".runner.lock", f"{repr(p.clock.now() - 100)}\n")
        p.files.lock(p.queue / ".runner.lock")
        runner.beat(1000 if mode == "stale" else None)
    args = ["--wait", "30"] if mode == "hang" else []
    result = runner.repo.run(cmd_job_submit, *args, "--", "child", str(code))
    assert result.returncode == code and "here" in result.stdout.splitlines()
    assert "Traceback" not in result.stderr and p.files.exists(p.cwd / ".test-record.json")
    assert "build queue unavailable" in result.stderr
    if mode == "hang":
        assert beats[0] > beats[1]
        assert "the runner is not responding" in result.stderr
        assert "the runner is not alive" not in result.stderr
    snapshot, = claimed
    running, = snapshot.values()
    assert running["state"] == "running" and running["fallback"] is True
    assert running["env"][env_name("CODETEAM_SESSION")] == "S1" and running["env"]["PATH"] == p.env["PATH"]
    job, = runner.jobs().values()
    assert job["state"] == "done" and job["fallback"] is True and job["exit"] == code and job["env"] == {}


@pytest.mark.parametrize("scenario", ["foreign", "claim"])
def test_only_runner_executes(runner, scenario):
    p = runner.p
    calls = []

    def count(call):
        calls.append(call.argv)
        return 0, Result(0)

    p.proc.programs["count"] = count
    p.files.ensure_folder(p.queue)
    if scenario == "claim":
        p.files.lock(p.queue / ".runner.lock")
        runner.beat(1000)
    else:
        p.files.write_atomic(p.queue / "x.json", "{}")
    p.clock.call_later(0.1, runner.tick)
    result = runner.repo.run(cmd_job_submit, "--wait", "0", "--", "count")
    assert result.returncode == 0 and calls == [("count",)]
    job, = runner.jobs().values()
    assert job["state"] == "done" and job["fallback"] is False
    status = runner.repo.run(cmd_job_status)
    assert status.returncode == 0 and "Traceback" not in status.stderr
    assert not any(line.startswith("x") for line in status.stdout.splitlines())


def test_fallback_previous_mtime(runner):
    p = runner.p
    p.files.ensure_folder(p.queue)
    p.files.lock(p.queue / ".runner.lock")
    runner.beat(1000)
    assert runner.repo.run(cmd_test, "--", "true").returncode == 0
    mtime = p.files.info(p.cwd / ".test-record.json").mtime
    assert runner.repo.run(cmd_job_submit, "--", "true").returncode == 0
    job, = runner.jobs().values()
    assert job["state"] == "done" and job["fallback"] is True
    assert isinstance(job["started"], float) and abs(job["record_mtime"] - mtime) < 0.001


@pytest.mark.parametrize("scope", [False, True])
def test_cached_does_not_submit(runner, scope):
    calls = []

    def count(call):
        calls.append(call.argv)
        return 0, Result(0)

    runner.p.proc.programs["count"] = count
    options = ["--key", "k pkg", "--scope", "pkg"] if scope else []
    args = [*options, "--", "count"]
    assert runner.repo.run(cmd_test, *args).returncode == 0
    if scope:
        runner.repo.write("NOTES.md", "b")
    cached = runner.repo.run(cmd_test, "--cached", *args)
    assert cached.returncode == 0 and "already recorded" in cached.stdout
    if scope:
        assert runner.repo.run(cmd_covered).returncode == 0
    else:
        submit = runner.repo.run(cmd_job_submit, "--cached", *args)
        assert submit.returncode == 0 and submit.stdout == cached.stdout
    assert calls == [("count",)] and not runner.jobs()


@pytest.mark.parametrize("command,code", [("true", 0), ("false", 1)])
def test_cached_wait(runner, command, code):
    args = ["--key", "f", "--", command]
    assert runner.repo.run(cmd_test, *args).returncode == code
    result = runner.repo.run(cmd_job_submit, "--cached", "--wait", "5", *args)
    assert result.returncode == code and "already recorded" in result.stdout
    assert ("zone-test: FAIL at" if code else "zone-test: PASS at") in result.stdout
    assert not runner.jobs()


def test_fallback_child_killed_records_signal(runner):
    import signal
    import sys

    p = runner.p
    p.files.ensure_folder(p.queue)
    p.files.lock(p.queue / ".runner.lock")
    runner.beat(1000)

    def child(call):
        assert call.new_session
        assert call.argv[3] in runner.jobs()
        assert env_name("CODETEAM_BUILDQ_TICKET") not in call.env
        p.clock.call_later(1, lambda: p.proc.signal(next(iter(runner.jobs().values()))["pid"], signal.SIGKILL))
        return 2, Result(0)

    p.proc.programs[sys.executable] = child
    result = runner.repo.run(cmd_job_submit, "--class", "dev", "--wait", "0", "--", "sh", "-c", 'kill -KILL "$PPID"')
    assert result.returncode == -9
    job, = runner.jobs().values()
    assert job["ticket"]
    assert job["fallback"] is True
    assert job["state"] == "done"
    assert job["exit"] == -9
    assert job.get("exit_reason") == "killed by SIGKILL"


@pytest.mark.parametrize("path", ["in-process", "client-gone", "stalled-claim", "double-fault"])
def test_fallback_cancel_stops_run(runner, path):
    from dan.zone.run_here import fallback_child

    p = runner.p
    p.files.ensure_folder(p.queue)
    p.files.lock(p.queue / ".runner.lock")
    runner.beat(1000)

    def sleep(call):
        p.clock.call_later(1, lambda: cmd_job_cancel([next(iter(runner.jobs()))], ports=p))
        return 3600, Result(0)

    p.proc.programs["sleep"] = sleep
    if path == "in-process":
        rc = runner.repo.run(cmd_job_submit, "--class", "dev", "--wait", "0", "--", "sleep", "3600").returncode
    else:
        ticket = "20990101-000000-abcdef"
        runner.save({"ticket": ticket, "kind": "run", "class": "dev",
                     "state": "queued" if path in ("stalled-claim", "double-fault") else "running",
                     "submitted": p.clock.now(), "key": "", "command": ["sleep", "3600"],
                     "worktree": str(p.cwd), "test_flags": [], "record": str(p.cwd / ".test-record.json"),
                     "pid": None, **({"fallback": True} if path == "client-gone" else {})})
        if path == "stalled-claim":
            p.files.write(job_claim_marker(p.queue, ticket), JobClaim(42, "fake-host", p.clock.now()).format())
        if path == "double-fault":
            original_lock = p.rules.queue_lock
            original_create = p.files.create_exclusive

            @contextmanager
            def stalled(ports, q, ticket=None):
                raise LockStall(ticket, 30)
                yield

            def denied(*args, **kwargs):
                raise PermissionError(13, "denied")

            p.rules.queue_lock = stalled
            p.files.create_exclusive = denied
            assert claim_fallback(p.queue, ticket, "runner unavailable", p.cwd / ".test-record.json", ports=p) is True
            p.rules.queue_lock = original_lock
            p.files.create_exclusive = original_create
            job, = runner.jobs().values()
            assert job["state"] == "queued" and not job.get("fallback")
            assert not p.files.exists(job_claim_marker(p.queue, ticket))
        p.env[env_name("CODETEAM_BUILDQ_TICKET")] = ticket
        rc = fallback_child(str(p.queue), ticket, ["--", "sleep", "3600"], ports=p)
    assert rc == -15
    job, = runner.jobs().values()
    assert job["state"] == "broken"
    assert job["reason"] == "cancelled"
    if path != "double-fault":
        assert job["exit"] == ("unknown" if path == "stalled-claim" else -15)
    if path == "stalled-claim":
        assert not p.files.exists(job_claim_marker(p.queue, ticket))


@pytest.mark.parametrize("pid_arrives_during_wait", [False, True], ids=["already-running", "spawning"])
def test_valid_nested_job_takes_no_second_ticket(runner, live_zone_pid, pid_arrives_during_wait):
    p = runner.p
    ticket = "20990101-000000-abcdef"
    p.files.ensure_folder(p.queue)
    job = {"ticket": ticket, "kind": "run", "state": "running", "fallback": True}
    if pid_arrives_during_wait:
        p.files.lock(p.queue / ".runner.lock")
        runner.beat()
        p.clock.call_later(0.5, lambda: runner.save(job, pid=42, pid_stamp=p.clock.now()))
    else:
        job.update(pid=42, pid_stamp=p.clock.now())
    runner.save(job)
    p.env[env_name("CODETEAM_BUILDQ_TICKET")] = ticket
    calls = []
    p.proc.programs["mark"] = lambda call: (calls.append(call.argv) or 0, Result(0))

    result = runner.repo.run(cmd_job_submit, "--", "mark")

    assert result.returncode == 0
    assert calls == [("mark",)]
    assert list(runner.jobs()) == [ticket]
    assert runner.starts == 0


@pytest.mark.parametrize("holder", ["missing", "queued", "done", "dead", "unrelated", "spawning"])
def test_bare_ticket_never_bypasses_verification(runner, live_zone_pid, holder):
    p = runner.p
    ticket = "20990101-000000-abcdef"
    p.env[env_name("CODETEAM_BUILDQ_TICKET")] = ticket
    p.files.ensure_folder(p.queue)
    p.files.lock(p.queue / ".runner.lock")
    runner.beat()
    calls = []
    p.proc.programs["mark"] = lambda call: (calls.append(call.argv) or 0, Result(0))
    if holder != "missing":
        pid = 999
        if holder in ("queued", "done"):
            pid = 42
        elif holder == "unrelated":
            p.proc.programs["alive"] = lambda call: (10000, Result(0))
            pid = p.proc.start_job(["alive"])
            p.proc.processes[42].parent = 1
            p.proc.processes[pid].parent = 1
        runner.save({"ticket": ticket, "kind": "run", "class": "dev",
                     "state": holder if holder in ("queued", "done") else "running",
                     "submitted": p.clock.now(), "key": "holder", "command": ["other"],
                     "worktree": "/other", "test_flags": [], "record": "/other/record",
                     "fallback": True, **({"pid": pid} if holder != "spawning" else {})})
    before = set(runner.jobs())

    result = runner.repo.run(cmd_job_submit, "--", "mark")

    assert result.returncode == 0
    added = set(runner.jobs()) - before
    assert len(added) == 1
    assert runner.jobs()[added.pop()]["state"] == "queued"
    assert calls == []


@pytest.mark.parametrize("path", ["child", "in-process"])
def test_fallback_records_pid_before_nested_submit(runner, live_zone_pid, path):
    from dataclasses import replace
    from dan.zone.run_here import fallback_child, run_here

    p = runner.p
    ticket = "20990101-000000-abcdef"
    p.files.ensure_folder(p.queue)
    runner.save({"ticket": ticket, "kind": "run", "class": "dev", "state": "running",
                 "submitted": p.clock.now(), "key": "", "command": ["outer"],
                 "worktree": str(p.cwd), "test_flags": [], "record": str(p.cwd / ".test-record.json"),
                 "fallback": True, "pid": 999, "pid_stamp": p.clock.now()})
    calls = []
    p.proc.programs["inner"] = lambda call: (calls.append(call.argv) or 0, Result(0))

    def outer(call):
        assert runner.jobs()[ticket]["pid"] == 42
        assert call.env[env_name("CODETEAM_BUILDQ_TICKET")] == ticket
        rc = cmd_job_submit(["--", "inner"], ports=replace(p, env=call.env))
        assert list(runner.jobs()) == [ticket]
        return 0, Result(rc)

    p.proc.programs["outer"] = outer
    if path == "child":
        p.env[env_name("CODETEAM_BUILDQ_TICKET")] = ticket
        rc = fallback_child(str(p.queue), ticket, ["--", "outer"], ports=p)
    else:
        rc = run_here(p.queue, ticket, "runner unavailable", ["--", "outer"], ports=p)

    assert rc == 0
    assert calls == [("inner",)]
    assert list(runner.jobs()) == [ticket]
