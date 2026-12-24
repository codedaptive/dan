# codechi:test zit
"""Stale queue records, reused process IDs, and concurrent removal."""
import json
import signal
from pathlib import Path

import pytest

from dan.buildq.slot.slot_always import SlotAlways
from dan.buildq.watchdog.sweep_queue import sweep_queue
from dan.model.process import Result
from dan.testing.buildq import child, job, process_listing


@pytest.mark.parametrize('always', [pytest.param(False, id='ordinary-duplicate'),
                                    pytest.param(True, id='always-not-stopped')])
def test_sweep_duplicates_and_orphans(ports, tmp_path, monkeypatch, always):
    files, proc = ports.files, ports.proc
    process_listing(proc)
    now = ports.clock.now()
    dead = child(proc, 0)
    old, new, other, reused1, reused2, wrong = [child(proc, 0, 60) for _ in range(6)]
    for number, (pid, state, kind, offset, tool, command, tree) in enumerate([
        (dead, "queued", "slot", 0, "test-child", "check", "a"),
        (old, "running", "slot", 1, "test-child", "check", "a"),
        (new, "running", "slot", 2, "test-child", "check", "a"),
        (other, "running", "slot", 3, "test-child", "test", "a"),
        (dead, "queued", "run", 0, "test-child", "check", "a"),
        (reused1, "running", "slot", -2, "test-child", "check", "b"),
        (reused2, "running", "slot", -1, "test-child", "check", "b"),
        (wrong, "running", "slot", .5, "cargo", "check", "a"),
    ], 1):
        ticket = str(number)
        row = job(ticket, state=state, kind=kind, pid=pid, tool=tool, submitted=now + offset,
                  command=["cargo", command], worktree=tree)
        if pid == old and always:
            row[SlotAlways.JOB_FLAG] = True
        files.write_atomic(tmp_path / f"{ticket}.json", json.dumps(row))

    def cancel(call):
        _, category, verb, ticket = call.argv
        assert (category, verb) == ("job", "cancel")
        path = Path(call.env["CODETEAM_QUEUE_DIR"]) / f"{ticket}.json"
        row = json.loads(files.read_text(path))
        if row["state"] != "queued":
            return 0, Result(1)
        files.write_atomic(path, json.dumps(dict(row, state="broken")))
        return 0, Result(0, b"cancelled")

    proc.programs[str(ports.root / "bin/zone-tool")] = cancel
    gone = tmp_path / "0-hhhhhh.json"
    files.symlink(gone, tmp_path / "pruned.json")
    listed = files.glob(tmp_path, "*.json")
    assert listed[0] == gone and len(listed) == 9
    lines = sweep_queue(ports, tmp_path)
    assert json.loads(files.read_text(tmp_path / "1.json"))["state"] == "broken"
    if always:
        assert proc.pid_alive(old)
    else:
        assert proc.wait(old) == -signal.SIGTERM
    assert all(proc.pid_alive(pid) for pid in (new, other, reused1, reused2, wrong))
    assert json.loads(files.read_text(tmp_path / "5.json"))["state"] == "queued"
    assert not any("hhhhhh" in line for line in lines)
