# codechi:test zit
import json

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.cmd_job_wait import cmd_job_wait
from dan.zone.cmd_job_wait_all import cmd_job_wait_all


@pytest.mark.parametrize("entry,settles,expected_count", [
    pytest.param("wait", False, 1, id="wait-past-30-minutes"),
    pytest.param("wait-all", False, 1, id="wait-all-two-tickets"),
    pytest.param("submit", False, 1, id="submit-wait-past-30-minutes"),
    pytest.param("wait", True, 0, id="settles-before-30-minutes"),
])
def test_queue_wait_fault(runner, entry, settles, expected_count):
    p = runner.p
    p.env[env_name("CODETEAM_BUILDQ_TICK")] = "60"
    p.files.ensure_folder(p.queue)
    p.files.lock(p.queue / ".runner.lock")
    p.files.write_atomic(p.queue.parent / "queue-runner.json", json.dumps({"beat": p.clock.now() + 3600}))
    started = p.clock.now()
    tickets = [f"20260101-000000-{i:06d}" for i in range(1, 3 if entry == "wait-all" else 2)]
    expected_folder = str(p.cwd / "job-tree-1")
    if entry != "submit":
        for index, ticket in enumerate(tickets, start=1):
            runner.save({"ticket": ticket, "kind": "run", "class": "dev", "state": "queued",
                         "submitted": started, "key": "k", "command": ["true"],
                         "worktree": str(p.cwd / f"job-tree-{index}"), "test_flags": [], "record": None})
    if settles:
        p.clock.call_later(600, lambda: runner.save(runner.jobs()[tickets[0]], state="done", exit=0))
    path = fault_log_path(p.home)
    snapshots = []
    if not settles:
        for delay in (1799, 1801):
            p.clock.call_later(delay, lambda: snapshots.append(
                p.files.read_text(path).splitlines() if p.files.exists(path) else []))
    if entry == "wait":
        result = runner.repo.run(cmd_job_wait, tickets[0], "--max", "2400")
    elif entry == "wait-all":
        result = runner.repo.run(cmd_job_wait_all, "--since", str(started), "--max", "2400", *tickets)
    else:
        result = runner.repo.run(cmd_job_submit, "--wait", "2400", "--", "true")
        tickets = list(runner.jobs())
        expected_folder = runner.jobs()[tickets[0]]["worktree"]
        assert expected_folder == str(p.cwd)
    lines = p.files.read_text(path).splitlines() if p.files.exists(path) else []
    assert len(lines) == expected_count
    if expected_count:
        assert [len(snapshot) for snapshot in snapshots] == [0, 1]
        fault = parse_fault_line(lines[0])
        assert fault is not None
        assert (fault.tool, fault.reason) == ("zone-tool", "queue-timeout")
        assert fault.minutes_lost == 30.0
        assert fault.folder == expected_folder
    assert p.clock.now() - started == (600 if settles else 2400)
    assert result.returncode == (0 if settles else 4), (result.stdout, result.stderr)
    if settles:
        assert result.stdout == "zone-test: PASS (exit 0)\n"
    else:
        assert result.stdout.splitlines() == [line for ticket in tickets for line in (
            "WAITING: queued, number 1 in class dev, estimated start unknown",
            f"WAITING: zone-tool job wait {ticket}")]
