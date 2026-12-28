# codechi:test zit
import errno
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


@pytest.mark.parametrize("seed_count,line_count", [
    pytest.param(1, 3, id="two-waiters-after-prior"),
    pytest.param(0, 2, id="two-waiters-no-prior"),
])
def test_bounded_lock_concurrent_repeated_fault(tmp_path, seed_count, line_count):
    files = LocalFiles()
    team_dir = tmp_path / "team-mine"
    team_dir.mkdir()
    path = team_dir / "lock"
    log = tmp_path / "faults.log"
    seed = format_fault_line(FaultRecord(SystemClock().now() - 300, "ccdan", "1", "lock-wait", str(team_dir / "prior"), 0))
    log.write_text(seed * seed_count, encoding="utf-8")
    a_counting, b_counting = threading.Event(), threading.Event()
    waits = []
    sent = []

    class WaiterClock(SystemClock):
        def __init__(self, mine, other):
            self.mine, self.other, self.calls = mine, other, 0

        def now(self):
            self.calls += 1
            if self.calls == 2:
                self.mine.set()
                waits.append(self.other.wait(10))
            return super().now()

    manifest = {"seats": {"orchestrator": "Sample coordinator"}}
    options = {"orchestrator": seat_name(manifest, "orchestrator"), "team": worktree_team(str(path)), "send": lambda *args: sent.append(args)}

    def wait_for_lock(clock):
        try:
            with bounded_lock(files, clock, path, log=log, bound=0.05, **options):
                pytest.fail("held lock was acquired")
        except FileError as error:
            return error.errno

    holder = files.lock(path)
    assert holder is not None
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            a = pool.submit(wait_for_lock, WaiterClock(a_counting, b_counting))
            b = pool.submit(wait_for_lock, WaiterClock(b_counting, a_counting))
            assert [a.result(), b.result()] == [errno.ETIMEDOUT, errno.ETIMEDOUT]
    finally:
        files.unlock(holder)
    assert waits == [True, True]
    lines = log.read_text(encoding="utf-8").splitlines()
    assert len(lines) == line_count
    assert all(parse_fault_line(line).reason == "lock-wait" for line in lines)
    assert len(sent) == 1
    assert sent[0][0] == "Sample coordinator"
    assert "lock-wait" in sent[0][1]
