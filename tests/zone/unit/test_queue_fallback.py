# codechi:test zit
"""Record answers, fallback ownership and runner transitions."""
import json
import sys
from dataclasses import replace

import pytest
from dan.model.process import Result
from dan.paths.pid_started import pid_started
from dan.zone.cmd_covered import cmd_covered
from dan.zone.cmd_job_status import cmd_job_status
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.cmd_test_run import cmd_test
from dan.zone.job_held import job_held


@pytest.mark.parametrize("mode,code", [("missing", 5), ("stale", 7), ("no-beat", 9), ("hang", 8)])
def test_fallback_ownership(runner, mode, code, monkeypatch):
    p = runner.p
    claimed = []

    def child(call):
        claimed.append(runner.jobs())
        return 0, Result(int(call.argv[1]), b"here\n")

    p.proc.programs["child"] = child
    if mode == "missing":
        p.env["CODETEAM_BUILDQ_LAUNCH"] = "/nonexistent"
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
    assert running["env"]["CODETEAM_SESSION"] == "S1" and running["env"]["PATH"] == p.env["PATH"]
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


def test_fallback_started_at_spawn(runner):
    p = runner.p
    p.files.ensure_folder(p.queue)
    p.files.lock(p.queue / ".runner.lock")
    runner.beat(1000)
    start_job = p.proc.start_job
    claimed, spawned, children, running, alive, held = [], [], [], [], [], []

    def child(call):
        ticket = call.env["CODETEAM_BUILDQ_TICKET"]

        def inspect():
            job = runner.jobs()[ticket]
            running.append(job)
            alive.append(p.proc.pid_alive(job["pid"], started=pid_started(job)))
            table = lambda: {900: (job["pid"], 0.0), job["pid"]: (1, 0.0)}
            held.append(job_held({"CODETEAM_BUILDQ_TICKET": ticket},
                                 ports=replace(p, pid=900, read_table=table)))

        p.clock.call_later(0, inspect)
        return 10, Result(0)

    p.proc.programs[sys.executable] = child

    def delayed_start(argv, **kwargs):
        job, = runner.jobs().values()
        claimed.append(job["started"])
        p.clock.sleep(5)
        pid = start_job(argv, **kwargs)
        children.append(pid)
        spawned.append(p.clock.now())
        return pid

    p.proc.start_job = delayed_start
    result = runner.repo.run(cmd_job_submit, "--", "true")
    job, = runner.jobs().values()
    assert result.returncode == 0 and job["state"] == "done" and job["fallback"] is True
    assert spawned[0] == claimed[0] + 5
    assert job["started"] == spawned[0]
    assert job["started"] != claimed[0]
    assert len(running) == 1 and running[0]["state"] == "running" and running[0]["pid"] == children[0]
    assert alive == [True]
    assert held == running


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

    p = runner.p
    p.files.ensure_folder(p.queue)
    p.files.lock(p.queue / ".runner.lock")
    runner.beat(1000)

    def child(call):
        assert call.new_session
        assert call.env["CODETEAM_BUILDQ_TICKET"] in runner.jobs()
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
