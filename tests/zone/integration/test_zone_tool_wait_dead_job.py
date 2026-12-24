# codechi:test zit
"""Child exits and runner heartbeats on the same deterministic clock."""
import json
import signal

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.testing.zone import Checkout
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.cmd_job_wait import cmd_job_wait

TICKET = "20261202-120000-abcdef"


@pytest.fixture
def queued(zone_ports):
    p = zone_ports
    p.env = {
        env_name("CODETEAM_BUILDQ_TICK"): "0.05",
        env_name("CODETEAM_BUILDQ_STALE"): "1",
        env_name("CODETEAM_BUILDQ_GONE_GRACE"): "1",
        env_name("CODETEAM_BUILDQ_START_WAIT"): "0.5",
        env_name("CODETEAM_BUILDQ_LAUNCH"): "/usr/bin/true",
        "ZONE_CHECK": "0",
    }
    p.files.ensure_folder(p.queue)
    p.proc.programs["/usr/bin/true"] = lambda call: (0, Result(0))
    p.proc.programs["sleep"] = lambda call: (float(call.argv[1]), Result(0))
    return Checkout(p, {"pkg/a.py": "a = 1"})


def _job(repo, state, now, pid=None):
    return {"ticket": TICKET, "kind": "run", "class": "dev", "state": state, "submitted": now,
            "key": "dead-job", "command": ["sleep", "600"], "worktree": str(repo), "test_flags": [],
            "record": None, "started": now if state == "running" else None, "pid": pid}


@pytest.mark.parametrize(
    "runner_beat,lock_mode,waiting_line",
    [
        pytest.param(3600, "fresh", None, id="fresh-beat"),
        pytest.param(-100, "fresh", "WAITING: the runner is not responding (last beat 100 s ago)", id="stale-beat"),
        pytest.param(None, "old", "WAITING: the runner is not responding (no beat)", id="no-beat"),
        pytest.param(None, "retake", None, id="fresh-retake"),
        pytest.param(None, "two-waiters", "WAITING: the runner is not responding (no beat)", id="two-waiters"),
    ],
)
def test_wait_queued_job_reports_runner_state(queued, runner_beat, lock_mode, waiting_line):
    p = queued.ports
    now = p.clock.now()
    taken = now - 100 if lock_mode in ("old", "two-waiters") else now
    p.files.write_atomic(p.queue / ".runner.lock", f"{repr(taken)}\n")
    p.files.lock(p.queue / ".runner.lock")
    if runner_beat is not None:
        p.files.write_atomic(p.queue.parent / "queue-runner.json", json.dumps({"beat": now + runner_beat}))
    if lock_mode == "retake":
        def retake():
            p.files.write_atomic(p.queue / ".runner.lock", f"{repr(p.clock.now())}\n")
            p.files.lock(p.queue / ".runner.lock")
            p.clock.call_later(0.5, retake)
        p.clock.call_later(0.5, retake)
    if lock_mode == "two-waiters":
        p.env[env_name("CODETEAM_BUILDQ_STALE")] = "2"
    p.files.write_atomic(p.queue / f"{TICKET}.json", json.dumps(_job(p.cwd, "queued", now)))
    results = []
    for _ in range(2 if lock_mode == "two-waiters" else 1):
        started = p.clock.now()
        process = queued.run(cmd_job_wait, TICKET, "--max", "1" if lock_mode == "two-waiters" else "5")
        results.append((process, p.clock.now() - started))
        if lock_mode == "two-waiters":
            p.clock.sleep(0.5)
    for process, elapsed in results:
        stdout, stderr = process.stdout, process.stderr
        lines = stdout.splitlines()
        assert process.returncode == 4, (stdout, stderr)
        if waiting_line is None:
            assert not any("not responding" in line for line in lines), stdout
        else:
            assert waiting_line in lines, stdout
        assert lines[-1] == f"WAITING: zone-tool job wait {TICKET}"
        if lock_mode == "old":
            assert elapsed < 1


@pytest.mark.parametrize("verb,death,runner,max_wait,grace,record_case", [
    ("wait", "killed", "beating", 0, 1, "none"),
    ("wait", "zombie", "beating", 0, 1, "none"),
    ("wait", "killed", "hung", 0, 600, "none"),
    ("submit", "killed", "beating", 0, 1, "none"),
    ("wait", "killed", "beating", 600, 1, "none"),
    ("wait", "null", "beating", 3, 1, "none"),
    ("wait", "null", "hung", 0, 600, "none"),
    ("wait", "null", "absent", 0, 1, "none"),
    ("wait", "null", "silent", 5, 600, "none"),
    ("wait", "killed", "silent", 5, 600, "none"),
    ("wait", "killed", "beating", 0, 1, "fresh"),
    ("wait", "killed", "beating", 0, 1, "stale"),
    ("wait", "killed", "beating", 0, 1, "stopped"),
    ("wait", "killed", "beating", 0, 1, "ccjin"),
    ("wait", "killed", "absent", 0, 1, "jin2"),
    ("wait", "null", "absent", 0, 1, "jin2"),
])
def test_waiting_cli_reports_dead_job(queued, verb, death, runner, max_wait, grace, record_case):
    p = queued.ports
    p.env[env_name("CODETEAM_BUILDQ_GONE_GRACE")] = str(grace)
    now = p.clock.now()
    if runner != "absent":
        if runner == "silent":
            p.files.write_atomic(p.queue / ".runner.lock", f"{repr(now - 100)}\n")
        p.files.lock(p.queue / ".runner.lock")
        if runner == "beating":
            p.files.write_atomic(p.queue.parent / "queue-runner.json", json.dumps({"beat": now + 3600}))
        elif runner == "hung":
            p.files.write_atomic(p.queue.parent / "queue-runner.json", json.dumps({"beat": now - 100}))
    pid = p.proc.start_job(["sleep", "600"], stream=False) if death != "null" else None
    job_path = p.queue / f"{TICKET}.json"
    if verb == "wait":
        job = _job(p.cwd, "running", now, pid)
        if record_case == "jin2":
            manifest = p.cwd / "team.toml"
            p.files.write_atomic(manifest, "[land]\njin = 2\n")
            job["env"] = {env_name("CODETEAM_MANIFEST"): str(manifest)}
        elif record_case != "none":
            record = p.cwd / "record.json"
            p.files.write_atomic(record, json.dumps({"result": "PASS", "exit": 0}))
            job.update(record=str(record), record_mtime=now + (1000 if record_case == "stale" else -1000))
            if record_case == "stopped":
                job.update(stopped=now, reason="hung: no output for 900 s, 0.0 CPU s (threshold 900 s)")
            if record_case == "ccjin":
                manifest = p.cwd / "team.toml"
                p.files.write_atomic(manifest, '[land]\njin = 2\nroot_files = ["jin.toml"]\n')
                job["env"] = {env_name("CODETEAM_MANIFEST"): str(manifest)}
        p.files.write_atomic(job_path, json.dumps(job))
        before = p.files.read_bytes(job_path)
    else:
        def started():
            nonlocal job_path, before
            jobs = [p.queue / name for name in p.files.list_folder(p.queue) if name.endswith(".json")]
            assert len(jobs) == 1
            job_path = jobs[0]
            job = json.loads(p.files.read_text(job_path))
            assert job["state"] == "queued"
            job.update(state="running", pid=pid, started=p.clock.now())
            p.files.write_atomic(job_path, json.dumps(job))
            before = p.files.read_bytes(job_path)
        p.clock.call_later(0.025, started)

    if pid:
        def stop():
            p.proc.signal(pid, signal.SIGKILL)
            if death == "killed":
                assert p.proc.wait(pid) == -signal.SIGKILL
        p.clock.call_later(0.075, stop)
    if verb == "wait":
        process = queued.run(cmd_job_wait, TICKET, "--max", str(max_wait))
    else:
        process = queued.run(cmd_job_submit, "--class", "dev", "--wait", "0", "--", "sh", "-c", "sleep 600")
    if pid:
        assert not p.proc.pid_alive(pid), "wait exited before the job was killed"
        if death == "zombie":
            assert p.proc.wait(pid) == -signal.SIGKILL
    stdout, stderr = process.stdout, process.stderr
    lines = stdout.splitlines()
    assert p.files.read_bytes(job_path) == before
    if (death == "null" or record_case == "ccjin") and runner == "beating":
        assert process.returncode == 4, (stdout, stderr)
        assert lines[-1] == f"WAITING: zone-tool job wait {TICKET}"
        assert not any(line.startswith("BROKEN:") for line in lines), stdout
    elif record_case == "fresh":
        assert process.returncode == 0, (stdout, stderr)
        assert any(line.startswith("zone-test: PASS (exit 0)") for line in lines), stdout
    elif record_case == "jin2":
        assert process.returncode == 3, (stdout, stderr)
        assert lines == ["BROKEN: no runner holds the queue and the job process is gone (exit unknown)"]
    else:
        assert process.returncode == 3, (stdout, stderr)
        if death == "null":
            reason = "the runner stopped before it started this job"
        elif record_case == "stopped":
            reason = "hung: no output for 900 s, 0.0 CPU s (threshold 900 s)"
        elif record_case == "ccjin":
            reason = ("ccjin gave no pass or fail verdict (an exit other than 0 or 1, zone-tool's no-check "
                      "code among them, a kill by signal, or a job the runner adopted after a restart)")
        else:
            reason = "process gone without a fresh record"
        adopted = "the runner adopted the job after a restart and could not collect its exit"
        assert lines.count(f"BROKEN: {reason} (exit unknown, {adopted})") == 1, stdout


def test_wait_reports_runner_could_not_start(queued):
    p = queued.ports
    p.files.write_atomic(p.queue / f"{TICKET}.json", json.dumps(_job(p.cwd, "queued", p.clock.now())))
    process = queued.run(cmd_job_wait, TICKET, "--max", "0")
    stdout, stderr = process.stdout, process.stderr
    assert process.returncode == 4, (stdout, stderr)
    lines = stdout.splitlines()
    assert any(line.startswith("WAITING: the runner could not start: ") for line in lines), stdout
    assert lines[-1] == f"WAITING: zone-tool job wait {TICKET}"
