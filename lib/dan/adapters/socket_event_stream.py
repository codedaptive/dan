from __future__ import annotations

import json
import select
import socket
from collections import deque
from collections.abc import Iterator
from time import monotonic

from dan.adapters.hc.decode_event import decode_event
from dan.adapters.hc.decode_reply import decode_reply
from dan.model.terminal_event import TerminalEvent
from dan.ports.event_stream import EventStream


class SocketEventStream(EventStream):
    def __init__(self, socket_path: str, labels: dict[str, str] | None = None, machine: str | None = None,
                 idle: float | None = None):
        self.ended = False
        self._machine, self._idle = machine, idle
        self._buffer = b""
        self._events: deque[TerminalEvent] = deque()
        self._sock = socket.socket(socket.AF_UNIX)
        try:
            self._sock.connect(socket_path)
            self._subscribe({} if labels is None else {"labels": labels})
        except BaseException:
            self.close()
            raise

    def _subscribe(self, params):
        request = {"jsonrpc": "2.0", "id": 1, "method": "events.subscribe", "params": params}
        self._sock.sendall((json.dumps(request) + "\n").encode())
        while b"\n" not in self._buffer:
            if not self._receive(None):
                raise ConnectionError("the core closed the socket before answering events.subscribe")
        line, _, self._buffer = self._buffer.partition(b"\n")
        decode_reply(line)
        self._decode()

    def _receive(self, timeout):
        if self._sock.fileno() < 0 or not select.select([self._sock], [], [], timeout)[0]:
            return False
        chunk = self._sock.recv(65536)
        if not chunk:
            self.ended = True
            self.close()
        self._buffer += chunk
        return bool(chunk)

    def _decode(self):
        *lines, self._buffer = self._buffer.split(b"\n")
        for line in lines:
            message = json.loads(line)
            if message["method"] not in ("event", "missed"):
                continue
            event = decode_event(message)
            if self._machine and event.terminal and not event.terminal.startswith(f"{self._machine}/"):
                continue
            self._events.append(event)

    def take(self, timeout: float = 0.0) -> list[TerminalEvent]:
        deadline = monotonic() + timeout
        while self._receive(0 if self._events else max(0, deadline - monotonic())):
            self._decode()
        events = list(self._events)
        self._events.clear()
        return events

    def close(self) -> None:
        self._sock.close()

    def __iter__(self) -> Iterator[TerminalEvent]:
        return self

    def __next__(self) -> TerminalEvent:
        deadline = None if self._idle is None else monotonic() + self._idle
        while not self._events:
            if not self._receive(None if deadline is None else max(0, deadline - monotonic())):
                self.close()
                raise StopIteration
            self._decode()
        return self._events.popleft()
