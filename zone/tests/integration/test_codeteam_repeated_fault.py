# codechi:test zit
import errno
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.failures.bounded_lock import bounded_lock
from dan.failures.format_fault_line import format_fault_line
from dan.failures.parse_fault_line import parse_fault_line
from dan.manifest.seats import seat_name
from dan.model.errors import FileError
from dan.model.fault_record import FaultRecord
from dan.model.worktree_team import worktree_team


@pytest.mark.parametrize("case,seed_count,line_count,notice_count,send_raises", [
    ("first", 0, 1, 0, False),
    ("second", 1, 2, 1, False),
    ("not-written", 2, 2, 0, False),
    ("send-raises", 1, 2, 1, True),
], ids=["first", "second", "not-written", "send-raises"])
def test_bounded_lock_raises_repeated_fault(tmp_path, case, seed_count, line_count, notice_count, send_raises):
    files = LocalFiles()
    clock = SystemClock()
    team_dir = tmp_path / "team-mine"
    team_dir.mkdir()
    path = team_dir / "lock"
    log = tmp_path / "faults.log"
    seed = format_fault_line(FaultRecord(clock.now() - 300, "ccdan", "1", "lock-wait", str(team_dir / "prior"), 0))
    log.write_text(seed * seed_count, encoding="utf-8")
    if case == "not-written":
        log.chmod(0o400)
        if os.access(log, os.W_OK):
            log.chmod(0o600)
            pytest.skip("current user can write a read-only file")
    sent = []

    def send(recipient, body):
        sent.append((recipient, body))
        if send_raises:
            raise RuntimeError("notice delivery failed")

    manifest = {"seats": {"orchestrator": "Sample coordinator"}}
    options = {"orchestrator": seat_name(manifest, "orchestrator"), "team": worktree_team(str(path)), "send": send}
    holder = files.lock(path)
    assert holder is not None
    try:
        with pytest.raises(FileError) as error:
            with bounded_lock(files, clock, path, log=log, bound=0.05, **options):
                pytest.fail("held lock was acquired")
    finally:
        files.unlock(holder)
        if case == "not-written":
            log.chmod(0o600)
    assert error.value.errno == errno.ETIMEDOUT
    lines = log.read_text(encoding="utf-8").splitlines()
    assert len(lines) == line_count
    assert all(parse_fault_line(line).reason == "lock-wait" for line in lines)
    assert len(sent) == notice_count
    if notice_count:
        assert sent[0][0] == "Sample coordinator"
        assert "Dan" in sent[0][1]
        assert "lock-wait" in sent[0][1]


@pytest.mark.parametrize("seed_count,line_count,step", [
    pytest.param(1, 3, 1, id="inversion-after-prior"),
    pytest.param(0, 2, 1, id="inversion-no-prior"),
    pytest.param(1, 3, 0, id="identical-after-prior"),
    pytest.param(0, 2, 0, id="identical-no-prior"),
])
def test_bounded_lock_concurrent_repeated_fault(tmp_path, seed_count, line_count, step):
    files = LocalFiles()
    team_dir = tmp_path / "team-mine"
    team_dir.mkdir()
    path = team_dir / "lock"
    log = tmp_path / "faults.log"
    wall = [float(int(SystemClock().now()))]
    seed = format_fault_line(FaultRecord(wall[0] - 300, "ccdan", "1", "lock-wait", str(team_dir / "prior"), 0))
    log.write_text(seed * seed_count, encoding="utf-8")
    a_ready, b_written = threading.Event(), threading.Event()
    waits = []
    sent = []

    class WaiterClock(SystemClock):
        def now(self):
            return wall[0]

        def monotonic(self):
            return 0.0

    class WaiterFiles(LocalFiles):
        def __init__(self, is_a):
            super().__init__()
            self.is_a = is_a

        def append(self, path, data, *, mode=0o666, locked=False):
            if self.is_a:
                a_ready.set()
                waits.append(b_written.wait(10))
            super().append(path, data, mode=mode, locked=locked)

    manifest = {"seats": {"orchestrator": "Sample coordinator"}}
    options = {"orchestrator": seat_name(manifest, "orchestrator"), "team": worktree_team(str(path)), "send": lambda *args: sent.append(args)}

    def wait_for_lock(waiter_files):
        try:
            with bounded_lock(waiter_files, WaiterClock(), path, log=log, bound=0.05, **options):
                pytest.fail("held lock was acquired")
        except FileError as error:
            if not waiter_files.is_a:
                b_written.set()
            return error.errno

    holder = files.lock(path)
    log_holder = files.lock(log)
    assert holder is not None and log_holder is not None
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            a = pool.submit(wait_for_lock, WaiterFiles(True))
            assert a_ready.wait(10)
            wall[0] += step
            b = pool.submit(wait_for_lock, WaiterFiles(False))
            assert [a.result(), b.result()] == [errno.ETIMEDOUT, errno.ETIMEDOUT]
    finally:
        files.unlock(log_holder)
        files.unlock(holder)
    assert waits == [True]
    lines = log.read_text(encoding="utf-8").splitlines()
    assert len(lines) == line_count
    records = [parse_fault_line(line) for line in lines]
    assert all(record.reason == "lock-wait" for record in records)
    assert len(sent) == 1
    assert records[-2].id and records[-1].id and records[-2].id != records[-1].id
    assert records[-2].time == wall[0] and records[-1].time == wall[0] - step
    if step == 0:
        left, right = (json.loads(line) for line in lines[-2:])
        del left["id"], right["id"]
        assert left == right
    assert sent[0][0] == "Sample coordinator"
    assert "lock-wait" in sent[0][1]
