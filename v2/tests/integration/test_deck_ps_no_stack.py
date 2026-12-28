# codechi:test zit
"""The deck does not pile up stalled process listings."""

import os
import signal
import threading
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import replace
from unittest.mock import patch

import pytest

from dan.deck.collect.snapshot import Cache, collect
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.testing.deck import ReadOnlyHerdr
from deck_support import silent_lane_fixture
from loop_support import deck_inputs


@pytest.mark.parametrize("case", [
    "hanging", "timeout", "survivor", "reused-pid", "lsof-fails",
    "raises-same-tick", "raises-later-tick", "standing-error",
])
def test_collect_ps_no_stack(tmp_path, request, case):
    release, started = threading.Event(), threading.Event()
    request.addfinalizer(release.set)
    calls, futures = [], []
    inputs = deck_inputs()
    base = inputs.clock.now()
    proc = inputs.proc
    cache = Cache()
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

    def ps(invocation):
        calls.append(invocation)
        n = len(calls)
        if (case, n) in {("hanging", 3), ("standing-error", 2)} or (case in {
                "timeout", "survivor", "reused-pid", "raises-later-tick"} and n == 1):
            started.set()
            release.wait()
        if n == 1 and case in {"timeout", "survivor", "reused-pid"}:
            raise ProcessError("timed out", timeout=10, pid=pid)
        if n == 1 and case in {"raises-same-tick", "raises-later-tick"}:
            raise RuntimeError("boom")
        if (case, n) in {("standing-error", 1), ("hanging", 2)}:
            return 0, Result(1)
        return 0, result

    programs = {"ps": ps, "survivor": lambda _: (1000, result),
                "lsof": lambda _: (6 if case == "lsof-fails" else 0, Result(0))}
    with patch.dict(proc.programs, programs), patch("dan.deck.collect.snapshot.ThreadPoolExecutor", RecordingPool):
        pid = proc.spawn_detached(["survivor"]) if case in {"survivor", "reused-pid"} else None

        def tick(offset, wait_s=15):
            with patch("dan.deck.collect.snapshot.PS_WAIT_S", wait_s):
                return collect(inputs, now=base + offset, herdr=herdr, cache=cache, **folders)

        if case == "hanging":
            first = tick(0)
            assert 12345 in first["builds"]["procs"][wt]
            assert not any(e.startswith("ps:") for e in first["errors"])
            assert any(e.startswith("ps: Command") for e in tick(5)["errors"])
            hung = tick(10, 0)
            assert started.wait(timeout=5)
            assert 12345 in hung["builds"]["procs"][wt]
            assert "ps: no answer in 0 s" in hung["errors"]
            for offset in (15, 20):
                snap = tick(offset)
                assert 12345 in snap["builds"]["procs"][wt]
                assert "ps: previous run is still running" in snap["errors"]
            assert len(calls) == 3
            return

        if case in {"timeout", "survivor", "reused-pid"}:
            tick(0, 0)
            assert started.wait(timeout=5)
            release.set()
            wait(futures)
            tick(5)
            assert len(calls) == 1
            tick(60)
            assert len(calls) == 1
            if case == "reused-pid":
                original = replace(proc.processes[pid])
                proc.signal(pid, signal.SIGKILL)
                proc.processes[pid] = replace(original, started_us=int((base + 6) * 1_000_000))
            snap = tick(65)
            if case == "survivor":
                assert len(calls) == 1
                tick(70)
                assert len(calls) == 1
                proc.signal(pid, signal.SIGKILL)
                snap = tick(75)
            assert len(calls) == 2
            if case == "reused-pid":
                assert not any(e.startswith("ps: backing off, pid") for e in snap["errors"])
            return

        if case == "lsof-fails":
            snap = tick(0)
            assert not any(e.startswith("ps:") for e in snap["errors"])
            assert 12345 in snap["builds"]["procs"][wt]
            tick(5)
            assert len(calls) == 2
            return

        if case in {"raises-same-tick", "raises-later-tick"}:
            if case == "raises-later-tick":
                tick(0, 0)
                assert started.wait(timeout=5)
                release.set()
                wait(futures)
                snap = tick(2)
            else:
                snap = tick(0)
            assert "ps: boom" in snap["errors"]
            snap = tick(5)
            assert len(calls) == 2
            assert not any(e.startswith("ps:") for e in snap["errors"])
            return

        snap = tick(0)
        assert any(e.startswith("ps: Command") for e in snap["errors"])
        for offset in (2, 4):
            snap = tick(offset)
            assert any(e.startswith("ps: Command") for e in snap["errors"])
            assert len(calls) == 1
        snap = tick(6, 0)
        assert started.wait(timeout=5)
        assert any(e.startswith("ps: Command") for e in snap["errors"])
        snap = tick(8)
        assert "ps: previous run is still running" in snap["errors"]
        assert any(e.startswith("ps: Command") for e in snap["errors"])
        release.set()
        wait(futures)
        snap = tick(10)
        assert len(calls) == 2
        assert not any(e.startswith("ps:") for e in snap["errors"])
