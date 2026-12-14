"""A controllable wall clock. Moving the wall leaves elapsed time alone."""
from collections.abc import Callable
from contextlib import contextmanager
from heapq import heappop, heappush
from itertools import count
from uuid import UUID

from dan.model.clock import duration


class FakeClock:
    def __init__(self, now: float = 0):
        self.wall_ns = round(now * 1_000_000_000)
        self.elapsed_ns = 0
        self._order = count()
        self._sessions = count(1)
        self._events: list[tuple[int, int, Callable[[], None]]] = []

    def new_sid(self) -> str:
        return str(UUID(int=next(self._sessions), version=4))

    def now(self) -> float:
        return self.wall_ns / 1_000_000_000

    def now_ns(self) -> int:
        return self.wall_ns

    def monotonic(self) -> float:
        return self.elapsed_ns / 1_000_000_000

    def sleep(self, seconds: float) -> None:
        self.advance_until(seconds, lambda: False)

    @contextmanager
    def periodic(self, seconds, action):
        interval = max(duration(seconds), 1e-9)
        active = True

        def repeat():
            if active:
                action()
                self.call_later(interval, repeat)

        repeat()
        try:
            yield
        finally:
            active = False

    def call_later(self, seconds: float, action: Callable[[], None]) -> None:
        """Arrange a state change during a sleep or bounded wait, without a real timer."""
        due = self.elapsed_ns + round(duration(seconds) * 1_000_000_000)
        heappush(self._events, (due, next(self._order), action))

    def advance_until(self, seconds: float | None, ready: Callable[[], bool]) -> None:
        """Run events in order until ready, the deadline, or an unbounded wait runs out of events."""
        end = None if seconds is None else self.elapsed_ns + round(duration(seconds) * 1_000_000_000)
        while not ready():
            if not self._events or (end is not None and self._events[0][0] > end):
                if end is not None and end > self.elapsed_ns:
                    self.wall_ns += end - self.elapsed_ns
                    self.elapsed_ns = end
                return
            due, _, action = heappop(self._events)
            self.wall_ns += due - self.elapsed_ns
            self.elapsed_ns = due
            action()
