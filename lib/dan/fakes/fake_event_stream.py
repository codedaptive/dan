from __future__ import annotations

from collections import deque
from collections.abc import Iterator
from weakref import WeakValueDictionary

from dan.model.terminal_event import TerminalEvent
from dan.ports.event_stream import EventStream


class FakeEventStream(EventStream):
    def __init__(self, streams: WeakValueDictionary, prefix: str, labels: frozenset[tuple[str, str]]):
        self.ended = False
        self._queue: deque[TerminalEvent] = deque()
        self._streams, self._key = streams, (id(self), prefix, labels)
        streams[self._key] = self

    def push(self, item: TerminalEvent) -> None:
        self._queue.append(item)

    def end(self) -> None:
        self.ended = True
        self.close()

    def take(self, timeout: float = 0.0) -> list[TerminalEvent]:
        events = list(self._queue)
        self._queue.clear()
        return events

    def close(self) -> None:
        self._streams.pop(self._key, None)

    def __iter__(self) -> Iterator[TerminalEvent]:
        return self

    def __next__(self) -> TerminalEvent:
        if not self._queue:
            raise StopIteration
        return self._queue.popleft()
