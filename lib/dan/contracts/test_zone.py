# codechi:test zit
"""Zone decisions with both file stores. No live jobs or clocks."""
import json
from types import SimpleNamespace

import pytest

from dan.model.errors import LockStall
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.ports.zone import ZoneRules


def test_queue_lock(rules: ZoneRules, files, record_folder):
    q = record_folder / "queue"
    files.ensure_folder(q)
    ports = SimpleNamespace(files=files, env={env_name("CODETEAM_BUILDQ_LOCK_WAIT"): "0"})
    with rules.queue_lock(ports, q, "t1"):
        assert files.lock(q / ".lock", timeout=0) is None
    token = files.lock(q / ".lock", timeout=0)
    assert token is not None
    try:
        with pytest.raises(LockStall) as error:
            with rules.queue_lock(ports, q, "t1"):
                pytest.fail("queue lock body ran while the lock was held")
        assert error.value.ticket == "t1"
    finally:
        files.unlock(token)


def test_queue_packages(rules: ZoneRules, files, record_folder):
    running = {"state": "running", "worktree": str(record_folder), "key": "one a"}
    waiting = {"worktree": str(record_folder), "key": "repo b test-group=unit"}
    for name in ("a", "b"):
        files.ensure_folder(record_folder / name)
    assert not rules.tree_busy([running], waiting)
    files.write_text(record_folder / "Cargo.toml", "[workspace]")
    assert rules.tree_busy([running], waiting)
    assert not rules.tree_busy([running], dict(waiting, worktree="elsewhere"))
    assert rules.lane_rel_path(str(record_folder / "a"), record_folder) == "a"


def test_watch_and_counts(rules: ZoneRules):
    assert rules.hang_settings({"CODETEAM_HANG_WINDOW": "10", "CODETEAM_HANG_CPU_PCT": "3"}) == (10.0, 3.0)
    assert rules.hang_settings({"CCDAN_HANG_WINDOW": "10", "CCDAN_HANG_CPU_PCT": "3"}) == (600.0, 1.0)
    watch = rules.hang_watch(*rules.hang_settings({"CODETEAM_HANG_WINDOW": "10"}), 0)
    watch.output(2)
    watch.sample(9, {123: 0})
    assert watch.hung(10) is None
    assert watch.hung(12)
    timer = rules.build_clock()
    timer.line(2, "Build complete! (1.2s)")
    assert timer.record(4) == {"build_seconds": 1.2}
    assert rules.lane_count_lines(["setup", "3 passed in 0.1s"]) == ["3 passed in 0.1s"]


def test_fallback_answer(rules: ZoneRules, files, record_folder):
    path = record_folder / "job.log"
    answer = "zone-test: PASS at 12:00 already recorded"
    wait = "zone-test: a run is already going in this worktree; waiting for its result"
    assert not rules.log_answered(path)
    files.write_text(path, wait + "\n" + answer)
    assert rules.log_answered(path)
    files.write_text(path, wait + "\r\n" + answer)
    assert not rules.log_answered(path)


def test_kind_entry(rules: ZoneRules):
    env = {"PYTHONPATH": "/project", "PYTEST_ADDOPTS": "-x", env_name("CODETEAM_SESSION"): "private"}
    command, child = rules.child_command(env, "python", "integration", True)
    assert command[0] == "python" and command[1].endswith("/bin/zone-pytest")
    assert command[2:] == ["-q", "-p", "no:cacheprovider", "--codeteam-kind=integration", "-x"]
    assert child == {"PYTHONPATH": "/project"}
    assert rules.child_command(env, "python", "unit", False)[0][:3] == ["python", "-m", "pytest"]


@pytest.mark.parametrize("keywords, expected", [
    pytest.param(
        {"tool": "zone-tool", "purpose": "update the queue", "outcome": "the queue is unchanged"},
        {"tool": "zone-tool", "reason": "lock-wait: gave up waiting for Q/.lock to update the queue (ticket t1); the queue is unchanged",
         "folder": None},
        id="tool",
    ),
    pytest.param(
        {"job": {"worktree": "/w/job-tree"}, "purpose": "update the queue", "outcome": "the queue is unchanged"},
        {"folder": "/w/job-tree", "reason": "lock-wait: gave up waiting for Q/.lock to update the queue (ticket t1); the queue is unchanged"},
        id="job",
    ),
    pytest.param(
        {"job": None, "purpose": "update the queue", "outcome": "the queue is unchanged"},
        {"folder": None, "reason": "lock-wait: gave up waiting for Q/.lock to update the queue (ticket t1); the queue is unchanged"},
        id="no-job",
    ),
])
def test_lock_wait_fault(rules: ZoneRules, files, record_folder, lock_clock, keywords, expected):
    cwd = record_folder / "cwd"
    ports = SimpleNamespace(files=files, clock=lock_clock, env={}, home=record_folder, cwd=cwd)
    rules.lock_wait_fault(ports, LockStall("t1", 5), **keywords)
    lines = files.read_text(fault_log_path(ports.home)).splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    for field, value in expected.items():
        assert record[field] == (str(cwd) if field == "folder" and value is None else value)
