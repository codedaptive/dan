from __future__ import annotations

from dan.model.errors import TerminalError
from dan.model.terminal_sent import TerminalSent


class FakeTerminalsInput:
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

    def type_text(self, terminal: str, text: str, machine: str | None = None) -> None:
        self._deliver(self.get(terminal, machine), text)

    def keys(self, terminal: str, keys: list[str], machine: str | None = None) -> None:
        codes = {"enter": "\r", "esc": "\x1b"}
        self._deliver(self.get(terminal, machine), "".join(codes.get(k, k) for k in keys))

    def interrupt(self, terminal: str, machine: str | None = None) -> str:
        t = self.get(terminal, machine)
        if not t.status:
            return "unknown"
        status = self._deliver(t, "\x1b")
        return "still_working" if status and status.state == "working" else "stopped"
