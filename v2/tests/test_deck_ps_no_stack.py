"""The deck does not pile up stalled process listings."""

import signal
import threading
from concurrent.futures import ThreadPoolExecutor, wait
from unittest.mock import patch

import pytest

from dan.deck.collect.snapshot import Cache, collect
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.testing.deck import NOW, ReadOnlyHerdr
from deck_support import silent_lane_fixture
from loop_support import deck_inputs


@pytest.mark.parametrize("case", ["hanging", "timeout", "survivor"])
def test_collect_ps_no_stack(tmp_path, request, case):
    release = threading.Event()
    request.addfinalizer(release.set)
    calls, futures = [], []
    inputs = deck_inputs()
    proc = inputs.proc
    cache = Cache()
    folders = silent_lane_fixture(tmp_path, tmp_path / "wt-a")
    herdr = ReadOnlyHerdr(agents=[], panes=[])
    result = Result(0, b"  PID ELAPSED ARGS\n  1 00:01 launchd\n")

    class RecordingPool(ThreadPoolExecutor):
        def submit(self, *args, **kwargs):
            future = super().submit(*args, **kwargs)
            futures.append(future)
            return future

    def ps(invocation):
        calls.append(invocation)
        release.wait()
        if case != "hanging" and len(calls) == 1:
            raise ProcessError("timed out", timeout=10, pid=pid)
        return 0, result

    with patch.dict(proc.programs, {"ps": ps, "survivor": lambda _: (1000, result)}), \
            patch("dan.deck.collect.snapshot.ThreadPoolExecutor", RecordingPool), \
            patch("dan.deck.collect.snapshot.PS_WAIT_S", 0):
        pid = proc.spawn_detached(["survivor"]) if case == "survivor" else None

        def tick(offset):
            collect(inputs, now=NOW + offset, herdr=herdr, cache=cache, **folders)

        tick(0)
        if case == "hanging":
            tick(5)
            tick(10)
            release.set()
            wait(futures)
            assert len(calls) == 1
            return

        release.set()
        wait(futures)
        tick(5)
        wait(futures)
        assert len(calls) == 1

        from dan.deck.collect.ps_guard import PS_BACKOFF_S

        assert PS_BACKOFF_S == 60
        tick(5 + PS_BACKOFF_S - 5)
        wait(futures)
        assert len(calls) == 1
        tick(5 + PS_BACKOFF_S)
        wait(futures)
        if case == "survivor":
            assert len(calls) == 1
            tick(5 + PS_BACKOFF_S + 5)
            wait(futures)
            assert len(calls) == 1
            proc.signal(pid, signal.SIGKILL)
            tick(5 + PS_BACKOFF_S + 10)
            wait(futures)
        assert len(calls) == 2
