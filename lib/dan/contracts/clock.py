"""Wall and elapsed time on both clocks."""
from uuid import UUID

import pytest

from dan.model.errors import ClockError
from dan.ports.clock import Clock

pytest_plugins = ["dan.contracts.program.clock"]


def test_wall_units(clock: Clock):
    before = clock.now()
    nanos = clock.now_ns()
    after = clock.now()
    assert isinstance(nanos, int)
    assert before - 1e-6 <= nanos / 1e9 <= after + 1e-6


def test_sleep(clock: Clock):
    wall, elapsed = clock.now(), clock.monotonic()
    clock.sleep(0)
    clock.sleep(0.0125)
    assert clock.monotonic() - elapsed >= 0.01249
    assert clock.now() - wall >= 0.01249


@pytest.mark.parametrize("seconds", [-1, float("nan"), float("inf"), 1e20])
def test_invalid_sleep(clock: Clock, seconds):
    with pytest.raises(ClockError):
        clock.sleep(seconds)


def test_periodic(clock: Clock):
    calls = []
    with clock.periodic(.01, lambda: calls.append(clock.monotonic())):
        for _ in range(100):
            if len(calls) >= 3:
                break
            clock.sleep(.005)
    assert len(calls) >= 3
    assert calls[2] - calls[0] >= .019
    finished = calls.copy()
    clock.sleep(.02)
    assert calls == finished


def test_session_ids(clock: Clock):
    first = clock.new_sid()
    assert UUID(first).version == 4 and first != clock.new_sid()
