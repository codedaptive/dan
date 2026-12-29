from __future__ import annotations

import json
import os
import select
import socket
from collections import deque
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from time import monotonic

from dan.adapters.hc.decode_lines import decode_lines
from dan.adapters.hc.decode_reply import decode_reply
from dan.adapters.hc.decode_terminal import decode_terminal
from dan.adapters.hc.hc_socket_path import hc_socket_path
from dan.adapters.hc.socket_failures import socket_failures
from dan.model.terminal import Terminal
from dan.model.terminal_core import TerminalCore
from dan.model.terminal_event import TerminalEvent
from dan.model.terminal_sent import TerminalSent
from dan.model.terminal_wait import TerminalWait
from dan.ports.event_stream import EventStream
from dan.ports.terminals import Terminals


def _rpc(stream, method, **params):
    request = {"jsonrpc": "2.0", "id": 1, "method": method,
               "params": {k: v for k, v in params.items() if v is not None}}
    stream.write((json.dumps(request) + "\n").encode())
    stream.flush()
    return decode_reply(stream.readline())


class _SocketEventStream(EventStream):
    def __init__(self, socket_path: str, labels: dict[str, str] | None, machine: str | None, idle: float | None):
        self.ended = False
        self._path, self._machine, self._idle = socket_path, machine, idle
        self._buffer = b""
        self._events: deque[TerminalEvent] = deque()
        self._sock = socket.socket(socket.AF_UNIX)
        try:
            with socket_failures(socket_path):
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
        with socket_failures(self._path):
            chunk = self._sock.recv(65536)
        if not chunk:
            self.ended = True
            self.close()
        self._buffer += chunk
        return bool(chunk)

    def _decode(self):
        events, self._buffer = decode_lines(self._buffer, self._machine)
        self._events.extend(events)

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


class SocketTerminals(Terminals):
    def __init__(self, socket_path: str):
        self._path = socket_path
        self._core: TerminalCore | None = None

    @classmethod
    def for_session(cls, session: str, environ: Mapping[str, str]) -> "SocketTerminals | None":
        path = hc_socket_path(session, environ, Path.home(), os.getuid(), Path.is_dir)
        return None if path is None else cls(str(path))

    @contextmanager
    def _connection(self):
        with socket_failures(self._path), socket.socket(socket.AF_UNIX) as sock:
            sock.connect(self._path)
            with sock.makefile("rwb") as stream:
                yield sock, stream

    def version(self) -> TerminalCore:
        if self._core is None:
            with self._connection() as (_, stream):
                hello = _rpc(stream, "hello", generation=1)
                status = _rpc(stream, "server.status")
                self._core = TerminalCore(status["version"], hello["generation"], status.get("installed_by"))
        return self._core.check()

    def _call(self, method, terminal=None, machine=None, **params):
        self.version()
        if terminal is not None:
            params["terminal"] = f"{machine}/{terminal}" if machine else terminal
        with self._connection() as (_, stream):
            return _rpc(stream, f"terminal.{method}", **params)

    def run(self, name: str, cwd: str, argv: list[str], labels: dict[str, str] | None = None,
            env: dict[str, str] | None = None, task: str | None = None, machine: str | None = None) -> Terminal:
        return decode_terminal(self._call("run", name=name, cwd=cwd, on=machine, env=env,
                                          argv=argv if task is None else [*argv, task], labels=labels))

    def list(self, labels: dict[str, str] | None = None, machine: str | None = None,
             finished: bool = False) -> list[Terminal]:
        result = self._call("list", labels=labels, on=machine, all=finished or None)
        return [decode_terminal(t) for t in result["terminals"]]

    def get(self, terminal: str, machine: str | None = None) -> Terminal:
        return decode_terminal(self._call("get", terminal, machine))

    def label(self, terminal: str, labels: dict[str, str], machine: str | None = None) -> Terminal:
        return decode_terminal(self._call("label", terminal, machine, labels=labels))

    def send(self, terminal: str, text: str, force: bool = False, machine: str | None = None) -> TerminalSent:
        result = self._call("send", terminal, machine, text=text, force=force)
        return TerminalSent(result["turn"], result.get("status"), result.get("started"))

    def wait(self, terminal: str, timeout: float | None = None, machine: str | None = None) -> TerminalWait:
        result = self._call("wait", terminal, machine, timeout=timeout)
        return TerminalWait(result["terminal"], result["ended"], result["reason"], result.get("status"),
                            result["turn"], result.get("exit_code"))

    def interrupt(self, terminal: str, machine: str | None = None) -> str:
        return self._call("interrupt", terminal, machine)["outcome"]

    def keys(self, terminal: str, keys: list[str], machine: str | None = None) -> None:
        self._call("keys", terminal, machine, keys=keys)

    def type_text(self, terminal: str, text: str, machine: str | None = None) -> None:
        self.keys(terminal, ["space" if char == " " else char for char in text], machine)

    def read(self, terminal: str, lines: int = 0, machine: str | None = None) -> str:
        return self._call("read", terminal, machine, lines=lines)["text"]

    def kill(self, terminal: str, machine: str | None = None) -> Terminal:
        return decode_terminal(self._call("kill", terminal, machine))

    def rm(self, terminal: str, machine: str | None = None) -> None:
        self._call("rm", terminal, machine)

    def events(self, labels: dict[str, str] | None = None, machine: str | None = None,
               idle: float | None = None) -> EventStream:
        self.version()
        return _SocketEventStream(self._path, labels, machine, idle)
