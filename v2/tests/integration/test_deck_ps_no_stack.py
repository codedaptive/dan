# codechi:test zit
"""The deck does not pile up stalled process listings."""

import os
import signal
import threading
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from dan.deck.collect.snapshot import Cache, collect
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.testing.deck import ReadOnlyHerdr
from deck_support import silent_lane_fixture
from loop_support import deck_inputs


@pytest.fixture
def rig(tmp_path, request):
    release, started = threading.Event(), threading.Event()
    request.addfinalizer(release.set)
    calls, futures = [], []
    inputs = deck_inputs()
    base, proc, cache = inputs.clock.now(), inputs.proc, Cache()
    wt = str(tmp_path / "wt-a")
    folders = silent_lane_fixture(tmp_path, tmp_path / "wt-a")
    os.utime(folders["projects_dir"] / "-tessa" / "sid-a" / "subagents" / "agent-s1.jsonl", (base - 780, base - 780))
    herdr = ReadOnlyHerdr(agents=[{"pane_id": "p-a", "name": "tessa-a", "agent_status": "working"}],
                          panes=[{"pane_id": "p-a", "label": "tessa-a"}])
    result = Result(0, f"  PID ELAPSED ARGS\n  12345 00:01 pytest {wt}/test_a.py\n".encode())

    class RecordingPool(ThreadPoolExecutor):
        def submit(self, *args, **kwargs):
            future = super().submit(*args, **kwargs)
            futures.append(future)
            return future

    def tick(offset, wait_s=15):
        with patch("dan.deck.collect.snapshot.PS_WAIT_S", wait_s):
            return collect(inputs, now=base + offset, herdr=herdr, cache=cache, **folders)

    with patch.dict(proc.programs, {"lsof": lambda _: (0, Result(0)), "survivor": lambda _: (1000, result)}), \
            patch("dan.deck.collect.snapshot.ThreadPoolExecutor", RecordingPool):
        yield SimpleNamespace(calls=calls, futures=futures, release=release, started=started, tick=tick,
                              wt=wt, proc=proc, base=base, result=result)


def test_collect_ps_hanging(rig):
    def ps(invocation):
        rig.calls.append(invocation)
        if len(rig.calls) == 3:
            rig.started.set()
            rig.release.wait()
        return 0, Result(1) if len(rig.calls) == 2 else rig.result

    rig.proc.programs["ps"] = ps
    first = rig.tick(0)
    assert 12345 in first["builds"]["procs"][rig.wt]
    assert not any(e.startswith("ps:") for e in first["errors"])
    assert any(e.startswith("ps: Command") for e in rig.tick(5)["errors"])
    hung = rig.tick(10, 0)
    assert rig.started.wait(timeout=5)
    assert 12345 in hung["builds"]["procs"][rig.wt]
    assert "ps: no answer in 0 s" in hung["errors"]
    assert "ps: previous run is still running" in hung["errors"]
    for offset in (15, 20):
        snap = rig.tick(offset)
        assert 12345 in snap["builds"]["procs"][rig.wt]
        assert "ps: previous run is still running" in snap["errors"]
    assert len(rig.calls) == 3


def _timeout_backoff(rig, pid):
    def ps(invocation):
        rig.calls.append(invocation)
        if len(rig.calls) == 2:
            rig.started.set()
            rig.release.wait()
            raise ProcessError("timed out", timeout=10, pid=pid)
        return 0, rig.result

    rig.proc.programs["ps"] = ps
    assert 12345 in rig.tick(0)["builds"]["procs"][rig.wt]
    rig.tick(5, 0)
    assert rig.started.wait(timeout=5)
    rig.release.set()
    wait(rig.futures)
    for offset in (10, 65):
        snap = rig.tick(offset)
        assert 12345 in snap["builds"]["procs"][rig.wt]
        assert len(rig.calls) == 2


def test_collect_ps_timeout(rig):
    _timeout_backoff(rig, None)
    rig.tick(70)
    assert len(rig.calls) == 3


def test_collect_ps_survivor(rig):
    pid = rig.proc.spawn_detached(["survivor"])
    _timeout_backoff(rig, pid)
    for offset in (70, 75):
        snap = rig.tick(offset)
        assert 12345 in snap["builds"]["procs"][rig.wt]
        assert len(rig.calls) == 2
    rig.proc.signal(pid, signal.SIGKILL)
    rig.tick(80)
    assert len(rig.calls) == 3


def test_collect_ps_reused_pid(rig):
    pid = rig.proc.spawn_detached(["survivor"])
    _timeout_backoff(rig, pid)
    original = replace(rig.proc.processes[pid])
    rig.proc.signal(pid, signal.SIGKILL)
    rig.proc.processes[pid] = replace(original, started_us=int((rig.base + 11) * 1_000_000))
    snap = rig.tick(70)
    assert len(rig.calls) == 3
    assert not any(e.startswith("ps: backing off, pid") for e in snap["errors"])


@pytest.mark.parametrize("error", [ProcessError("lsof timed out", timeout=5), ProcessError("lsof failed")],
                         ids=["timeout", "failure"])
def test_collect_ps_lsof_fails(rig, error):
    def ps(invocation):
        rig.calls.append(invocation)
        return 0, rig.result

    def lsof(_):
        raise error

    rig.proc.programs.update(ps=ps, lsof=lsof)
    snap = rig.tick(0)
    assert not any(e.startswith("ps:") for e in snap["errors"])
    assert 12345 in snap["builds"]["procs"][rig.wt]
    rig.tick(5)
    assert len(rig.calls) == 2


def test_collect_ps_raises_same_tick(rig):
    def ps(invocation):
        rig.calls.append(invocation)
        if len(rig.calls) == 1:
            raise RuntimeError("boom")
        return 0, rig.result

    rig.proc.programs["ps"] = ps
    snap = rig.tick(0)
    assert "ps: boom" in snap["errors"]
    snap = rig.tick(5)
    assert len(rig.calls) == 2
    assert not any(e.startswith("ps:") for e in snap["errors"])


def test_collect_ps_raises_later_tick(rig):
    def ps(invocation):
        rig.calls.append(invocation)
        if len(rig.calls) == 1:
            rig.started.set()
            rig.release.wait()
            raise RuntimeError("boom")
        return 0, rig.result

    rig.proc.programs["ps"] = ps
    rig.tick(0, 0)
    assert rig.started.wait(timeout=5)
    rig.release.set()
    wait(rig.futures)
    snap = rig.tick(2)
    assert "ps: boom" in snap["errors"]
    snap = rig.tick(5)
    assert len(rig.calls) == 2
    assert not any(e.startswith("ps:") for e in snap["errors"])


def test_collect_ps_standing_error(rig):
    def ps(invocation):
        rig.calls.append(invocation)
        if len(rig.calls) == 2:
            rig.started.set()
            rig.release.wait()
        return 0, Result(1) if len(rig.calls) == 1 else rig.result

    rig.proc.programs["ps"] = ps
    snap = rig.tick(0)
    assert any(e.startswith("ps: Command") for e in snap["errors"])
    for offset in (2, 4):
        snap = rig.tick(offset)
        assert any(e.startswith("ps: Command") for e in snap["errors"])
        assert len(rig.calls) == 1
    snap = rig.tick(6, 0)
    assert rig.started.wait(timeout=5)
    assert any(e.startswith("ps: Command") for e in snap["errors"])
    snap = rig.tick(8)
    assert "ps: previous run is still running" in snap["errors"]
    assert any(e.startswith("ps: Command") for e in snap["errors"])
    rig.release.set()
    wait(rig.futures)
    snap = rig.tick(10)
    assert len(rig.calls) == 2
    assert not any(e.startswith("ps:") for e in snap["errors"])
