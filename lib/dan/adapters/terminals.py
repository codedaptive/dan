from __future__ import annotations

import json
import socket
from contextlib import contextmanager

from dan.adapters.hc.decode_reply import decode_reply
from dan.adapters.hc.decode_terminal import decode_terminal
from dan.adapters.socket_event_stream import SocketEventStream
from dan.model.terminal import Terminal
from dan.model.terminal_core import TerminalCore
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


class SocketTerminals(Terminals):
    def __init__(self, socket_path: str):
        self._path = socket_path
        self._core: TerminalCore | None = None

    @contextmanager
    def _connection(self):
        with socket.socket(socket.AF_UNIX) as sock:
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

    def list(self, labels: dict[str, str] | None = None, machine: str | None = None) -> list[Terminal]:
        result = self._call("list", labels=labels, on=machine)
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

    def read(self, terminal: str, lines: int = 0, machine: str | None = None) -> str:
        return self._call("read", terminal, machine, lines=lines)["text"]

    def kill(self, terminal: str, machine: str | None = None) -> Terminal:
        return decode_terminal(self._call("kill", terminal, machine))

    def rm(self, terminal: str, machine: str | None = None) -> None:
        self._call("rm", terminal, machine)

    def events(self, labels: dict[str, str] | None = None, machine: str | None = None,
               idle: float | None = None) -> EventStream:
        self.version()
        return SocketEventStream(self._path, labels, machine, idle)
