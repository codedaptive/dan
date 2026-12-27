from __future__ import annotations
from collections.abc import Callable, Set
from dataclasses import replace
from itertools import count
from weakref import WeakValueDictionary

from dan.fakes.terminals_stream import FakeEventStream
from dan.model.errors import TerminalError
from dan.model.terminal import Terminal
from dan.model.terminal_core import TerminalCore
from dan.model.terminal_event import TerminalEvent
from dan.model.terminal_sent import TerminalSent
from dan.model.terminal_status import TerminalStatus
from dan.model.terminal_wait import TerminalWait
from dan.ports.event_stream import EventStream
from dan.ports.terminals import Terminals


class FakeTerminals(Terminals):
    def __init__(self, core: TerminalCore = TerminalCore("0.1.23", 1),
                 on_input: Callable[[str, str], None] | None = None, machines: Set[str] = frozenset(),
                 on_start: Callable[[str, list[str], dict[str, str]], None] | None = None):
        self._core, self._input, self._machines, self._start = core, on_input, machines, on_start
        self._down = False
        self._terms: dict[str, Terminal] = {}
        self._screens: dict[str, str] = {}
        self._ids, self._seq, self._streams = count(1), count(1), WeakValueDictionary()

    def version(self) -> TerminalCore:
        if self._down:
            raise TerminalError("core_unreachable", "core stopped")
        return self._core.check()

    def _scope(self, machine):
        self.version()
        if machine is not None and machine not in self._machines:
            raise TerminalError("machine_unknown", machine)
        return f"{machine}/" if machine else ""

    def _emit(self, term, event, **fields):
        item = TerminalEvent(next(self._seq), event, term.address, **fields)
        for (_, prefix, labels), stream in self._streams.items():
            matches = labels <= term.labels.items() or (event == "labels" and labels <= fields["labels"].items())
            if term.address.startswith(prefix) and matches:
                stream.push(item)

    def events(self, labels: dict[str, str] | None = None, machine: str | None = None,
               idle: float | None = None) -> EventStream:
        return FakeEventStream(self._streams, self._scope(machine), frozenset((labels or {}).items()))

    def list(self, labels: dict[str, str] | None = None, machine: str | None = None) -> list[Terminal]:
        prefix = self._scope(machine)
        return [t for t in self._terms.values() if t.state == "live" and t.address.startswith(prefix)
                and (labels or {}).items() <= t.labels.items()]

    def run(self, name: str, cwd: str, argv: list[str], labels: dict[str, str] | None = None,
            env: dict[str, str] | None = None, task: str | None = None, machine: str | None = None) -> Terminal:
        if any(t.name == name and t.address.rpartition("/")[0] == (machine or "") for t in self.list(machine=machine)):
            raise TerminalError("name_taken", name)
        address = f"{self._scope(machine)}t{next(self._ids)}"
        term = Terminal(address, name, cwd, tuple(argv) + (() if task is None else (task,)), dict(labels or {}), "live")
        self._terms[address], self._screens[address] = term, ""
        self._emit(term, "created")
        if self._start is not None:
            self._start(address, list(term.argv), env or {})
        return term

    def get(self, terminal: str, machine: str | None = None) -> Terminal:
        if machine is None and "/" in terminal:
            machine, terminal = terminal.split("/", 1)
        prefix = self._scope(machine)
        for t in reversed(self._terms.values()):
            if t.address == prefix + terminal or (t.name == terminal and t.address.rpartition("/")[0] == (machine or "")):
                return t
        raise TerminalError("not_found", terminal)

    def label(self, terminal: str, labels: dict[str, str], machine: str | None = None) -> Terminal:
        t = self.get(terminal, machine)
        updated = {k: v for k, v in (t.labels | labels).items() if v}
        self._terms[t.address] = replace(t, labels=updated)
        self._emit(t, "labels", labels=updated)
        return self._terms[t.address]

    def report(self, terminal: str, state: str, kind: str | None = None, app: str = "", msg: str = "") -> None:
        t = self.get(terminal)
        status = TerminalStatus(state, kind, app, msg=msg)
        ended = t.status is not None and t.status.state == "working" and state != "working"
        self._terms[t.address] = replace(t, status=status, turn=t.turn + ended)
        self._emit(t, "status", status=status)
        if ended:
            self._emit(t, "turn", turn=t.turn + 1, state=state)

    def write(self, terminal: str, text: str) -> None:
        self._screens[self.get(terminal).address] += text

    def read(self, terminal: str, lines: int = 0, machine: str | None = None) -> str:
        return "".join(self._screens[self.get(terminal, machine).address].splitlines(True)[-lines:])

    def _deliver(self, t, text):
        if t.state == "finished":
            raise TerminalError("finished", t.address)
        if self._input:
            self._input(t.address, text)
        return self.get(t.address).status

    def send(self, terminal: str, text: str, force: bool = False, machine: str | None = None) -> TerminalSent:
        t = self.get(terminal, machine)
        if t.status and t.status.state == "blocked" and not force:
            raise TerminalError("blocked", t.address)
        status = self._deliver(t, text + "\r")
        return TerminalSent(t.turn, t.status and t.status.state, status and status.state == "working")

    def keys(self, terminal: str, keys: list[str], machine: str | None = None) -> None:
        codes = {"enter": "\r", "esc": "\x1b"}
        self._deliver(self.get(terminal, machine), "".join(codes.get(k, k) for k in keys))

    def interrupt(self, terminal: str, machine: str | None = None) -> str:
        t = self.get(terminal, machine)
        if not t.status:
            return "unknown"
        status = self._deliver(t, "\x1b")
        return "still_working" if status and status.state == "working" else "stopped"

    def wait(self, terminal: str, timeout: float | None = None, machine: str | None = None) -> TerminalWait:
        t = self.get(terminal, machine)
        if t.state == "finished":
            return TerminalWait(t.address, True, "exit", turn=t.turn, exit_code=t.exit_code)
        word = t.status and t.status.state
        ended = word not in (None, "working")
        return TerminalWait(t.address, ended, "status" if ended else "timeout", word, t.turn)

    def _finish(self, t, reason, code=None):
        self._terms[t.address] = replace(t, state="finished", status=None, reason=reason, exit_code=code)
        self._emit(t, "status")
        self._emit(t, "finished", reason=reason, exit_code=code)
        return self._terms[t.address]

    def exit(self, terminal: str, code: int) -> None:
        self._finish(self.get(terminal), "exited", code)

    def lose(self, terminal: str, reason: str = "signaled") -> None:
        self._emit(self.get(terminal), "lost", reason=reason)

    def kill(self, terminal: str, machine: str | None = None) -> Terminal:
        return self._finish(self.get(terminal, machine), "killed")

    def rm(self, terminal: str, machine: str | None = None) -> None:
        t = self.get(terminal, machine)
        if t.state == "live":
            raise TerminalError("live", terminal)
        del self._terms[t.address], self._screens[t.address]
        self._emit(t, "removed")

    def stop(self) -> None:
        for stream in tuple(self._streams.values()):
            stream.end()
        for term in self._terms.values():
            if term.state == "live":
                self._finish(term, "lost")

    def down(self) -> None:
        self.stop()
        self._down = True

    def restart(self) -> None:
        self.stop()
        self._terms.clear()
        self._screens.clear()
        self._down = False
