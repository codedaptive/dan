# codechi:test zit
"""Unit tests for the watchdog's queue sweep (sweep_queue): a zone-tool that fails to cancel a dead queued job is
logged with its exit code and the last line of its stderr, and the sweep goes on to cancel the next job. The queue is a
temp folder and zone-tool a fake: nothing here touches a real queue."""

import json
import re

import pytest
from dan.buildq.watchdog.runs import runs
from dan.buildq.watchdog.sweep_queue import sweep_queue
from dan.model.process import Result


@pytest.mark.parametrize("duration, expected", [pytest.param(6, False, id="ps-timeout")])
def test_runs(ports, tmp_path, duration, expected):
    ports.env["CODETEAM_QUEUE_DIR"] = str(tmp_path)
    ports.proc.programs["cargo"] = lambda call: (60, Result(0))
    pid = ports.proc.start_job(["cargo"], stream=False)
    calls = []
    ports.proc.programs["ps"] = lambda call: (calls.append(call.argv) or duration, Result(0, b"cargo"))
    assert runs(ports, {"pid": pid, "started": 1800000000, "tool": "cargo"}) is expected
    assert calls == [("ps", "-ww", "-o", "command=", "-p", str(pid))]


@pytest.mark.parametrize(
    "failed, cancelled, stderr",
    [("ticket-a", "ticket-b", "Traceback (most recent call last):\n  import failed\n"
      "ModuleNotFoundError: No module named 'codeteam_jj_file_list'\n")],
    ids=["cancel-fails-then-next-job-is-cancelled"],
)
def test_sweep_queue_logs_failed_cancel_and_continues(ports, tmp_path, capsys, failed, cancelled, stderr):
    for name in ("first.json", "second.json"):
        ports.files.append(tmp_path / name, b"")
    for path, ticket in zip(ports.files.glob(tmp_path, "*.json"), (failed, cancelled)):
        ports.files.write_atomic(path, json.dumps({
            "kind": "slot", "state": "queued", "ticket": ticket, "pid": 123,
            "command": ["build"], "worktree": "/scratch/tree",
        }))

    calls = []

    def cancel(call):
        calls.append(call.argv)
        if call.argv[-1] == failed:
            return 0, Result(1, stderr=stderr.encode())
        return 0, Result(0, f"{cancelled}: cancelled\n".encode())

    ports.proc.programs[str(ports.root / "bin/zone-tool")] = cancel
    lines = sweep_queue(ports, tmp_path)
    assert [argv[-1] for argv in calls] == [failed, cancelled]
    assert lines == [f"cancelled {cancelled}: queued build whose process is not verified alive (/scratch/tree)"]
    logged = [line for line in capsys.readouterr().out.splitlines() if failed in line]
    assert len(logged) == 1
    assert re.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} queue: ", logged[0])
    assert "exit 1" in logged[0]
    assert "ModuleNotFoundError: No module named 'codeteam_jj_file_list'" in logged[0]
