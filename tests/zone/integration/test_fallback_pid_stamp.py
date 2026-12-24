# codechi:test zit
import sys

import pytest
from dan.fakes.proc import Process
from dan.model.process import Result
from dan.zone.claim_fallback import claim_fallback
from dan.zone.run_here import fallback_child, run_here


@pytest.mark.parametrize("point", ["claim", "spawn", "fallback_child"])
def test_fallback_pid_stamp_at_each_write(runner, live_zone_pid, point):
    p = runner.p
    ticket = "20990101-000000-abcdef"
    record = p.cwd / ".test-record.json"
    p.files.ensure_folder(p.queue)
    runner.save({"ticket": ticket, "kind": "run", "class": "dev", "state": "queued",
                 "submitted": p.clock.now(), "key": "", "command": ["probe"],
                 "worktree": str(p.cwd), "test_flags": [], "record": str(record)})
    claim_time = p.clock.now()
    assert claim_fallback(p.queue, ticket, "runner unavailable", record, ports=p) is True
    if point == "claim":
        job = runner.jobs()[ticket]
        assert job["pid"] == p.pid
        assert type(job.get("pid_stamp")) in (int, float)
        assert job["pid_stamp"] == claim_time
        return

    p.clock.sleep(3)
    snapshots = []
    if point == "spawn":
        def child(call):
            def capture():
                pid, process = next((pid, process) for pid, process in p.proc.processes.items()
                                    if process.invocation.argv[3:4] == (sys.executable,))
                snapshots.append((runner.jobs()[ticket], pid, process.started_us / 1_000_000))

            p.clock.sleep(0.5)
            p.clock.call_later(0.1, capture)
            return 1, Result(0)

        p.proc.programs[sys.executable] = child
        assert run_here(p.queue, ticket, "runner unavailable", ["--", "probe"], ports=p) == 0
    else:
        def probe(call):
            snapshots.append((runner.jobs()[ticket], p.pid, p.clock.now()))
            return 0, Result(0)

        p.proc.programs["probe"] = probe
        assert fallback_child(str(p.queue), ticket, ["--", "probe"], ports=p) == 0

    (job, pid, started), = snapshots
    assert job["pid"] == pid
    assert type(job.get("pid_stamp")) in (int, float)
    assert job["pid_stamp"] >= started


@pytest.mark.parametrize("reused,expected", [(False, True), (True, False)], ids=["original", "reused"])
def test_fallback_stamp_rejects_reused_pid(runner, live_zone_pid, reused, expected):
    p = runner.p
    ticket = "20990101-000000-abcdef"
    record = p.cwd / ".test-record.json"
    p.files.ensure_folder(p.queue)
    runner.save({"ticket": ticket, "kind": "run", "class": "dev", "state": "queued",
                 "submitted": p.clock.now(), "key": "", "command": ["probe"],
                 "worktree": str(p.cwd), "test_flags": [], "record": str(record)})
    assert claim_fallback(p.queue, ticket, "runner unavailable", record, ports=p) is True
    if reused:
        p.clock.sleep(3)
        original = p.proc.processes[p.pid]
        p.proc.processes[p.pid] = Process(original.invocation, p.clock.now_ns() // 1000,
                                          original.parent, original.group, p.clock.monotonic() + 10000)
    job = runner.jobs()[ticket]
    assert job["pid"] == p.pid
    assert p.job_pid_alive(job) is expected
