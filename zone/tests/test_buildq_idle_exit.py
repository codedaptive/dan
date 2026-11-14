import fcntl
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def buildq(monkeypatch, tmp_path):
    name = "codeteam_buildq"
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "bin" / "codeteam-buildq"))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    loader.exec_module(module)
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "run" / "queue"))
    monkeypatch.setenv("CODETEAM_BUILDQ_TICK", "0")
    monkeypatch.setenv("CODETEAM_BUILDQ_IDLE_EXIT", "1")
    monkeypatch.chdir(tmp_path)
    clock = SimpleNamespace(now=0)
    # The fake sleep moves the fake clock, so a wait bounded by monotonic() (take_runner_lock's 0.5 s retry) ends.
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: clock.now,
                                                        sleep=lambda s: setattr(clock, "now", clock.now + s)))
    fds = []
    take_lock = module.take_runner_lock

    def tracked_lock(q, wait):
        fd = take_lock(q, wait)
        if fd is not None:
            fds.append(fd)
        return fd

    monkeypatch.setattr(module, "take_runner_lock", tracked_lock)
    yield module, clock
    lock_path = tmp_path / "run" / "queue" / ".runner.lock"
    for fd in set(fds):
        try:
            if os.fstat(fd).st_ino == lock_path.stat().st_ino:
                os.close(fd)
        except OSError:
            pass


def queued_job(q):
    job = {"ticket": "race", "kind": "run", "class": "dev", "state": "queued",
           "key": "one zone/tests", "command": ["swift", "test"], "submitted": 0,
           "tool": "zone-tool", "env": {}, "record": str(q.parent / "record.json")}
    (q / "race.json").write_text(json.dumps(job))


def test_idle_exit_ticks_job_submitted_after_last_listing(buildq, monkeypatch):
    module, clock = buildq
    ticks = []

    def tick(runner):
        ticks.append(1)
        clock.now += 10
        if len(ticks) == 1:
            queued_job(runner.q)
            return False
        if len(ticks) == 2:
            job = json.loads((runner.q / "race.json").read_text())
            job["state"] = "done"
            (runner.q / "race.json").write_text(json.dumps(job))
            return True
        return False

    monkeypatch.setattr(module.Runner, "tick", tick)
    assert module.main([]) == 0
    assert len(ticks) == 3
    assert json.loads((Path(os.environ["CODETEAM_QUEUE_DIR"]) / "race.json").read_text())["state"] == "done"


def test_idle_recheck_lists_queue_with_runner_lock_released(buildq, monkeypatch):
    module, clock = buildq
    probes = []
    original_all = module.Queue.all

    def tick(runner):
        clock.now += 10
        return False

    def check_lock(queue):
        fd = os.open(queue.q / ".runner.lock", os.O_RDWR)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                probes.append(True)
            except BlockingIOError:
                probes.append(False)
        finally:
            os.close(fd)
        return original_all(queue)

    monkeypatch.setattr(module.Runner, "tick", tick)
    monkeypatch.setattr(module.Queue, "all", check_lock)
    assert module.main([]) == 0
    assert probes == [True]


def test_idle_exit_without_queued_job_does_not_tick_again(buildq, monkeypatch):
    module, clock = buildq
    ticks = []

    def tick(runner):
        ticks.append(1)
        clock.now += 10
        return False

    monkeypatch.setattr(module.Runner, "tick", tick)
    assert module.main([]) == 0
    assert len(ticks) == 1


def test_idle_exit_leaves_queued_job_when_retake_is_lost(buildq, monkeypatch):
    module, clock = buildq
    ticks = []
    attempts = []
    take_lock = module.take_runner_lock

    def tick(runner):
        ticks.append(1)
        clock.now += 10
        queued_job(runner.q)
        return False

    def lose_retake(q, wait):
        attempts.append(wait)
        if len(attempts) == 2:
            return None
        return take_lock(q, wait)

    monkeypatch.setattr(module.Runner, "tick", tick)
    monkeypatch.setattr(module, "take_runner_lock", lose_retake)
    assert module.main([]) == 0
    assert attempts == [False, False]
    assert len(ticks) == 1
    assert json.loads((Path(os.environ["CODETEAM_QUEUE_DIR"]) / "race.json").read_text())["state"] == "queued"
