from __future__ import annotations

from dan.buildq.slot.platform_signals import platform_signals
from dan.model.errors import ProcessError

PASS_ON_AFTER = 2.0  # seconds after an INT or QUIT to this process before it goes to a child still running


class ForwardSignals:

    def __init__(self, ports) -> None:
        self.ports = ports
        self.child: int | None = None
        self.held: list[int] = []
        self.due: dict[int, float] = {}
        self.waiting = False

    def between(self) -> None:
        self.child, self.held, self.due, self.waiting = None, [], {}, True

    def receive(self, n: int, _frame: object) -> None:
        if self.waiting:
            raise SystemExit(128 + n)
        if n in platform_signals("SIGINT", "SIGQUIT"):
            self.due.setdefault(n, self.ports.clock.monotonic() + PASS_ON_AFTER)
        elif self.child:
            self._send(n)
        else:
            self.held.append(n)

    def _send(self, number):
        try:
            self.ports.proc.signal(self.child, number)
        except ProcessError:
            if self.ports.proc.pid_alive(self.child):
                raise

    def started(self, child: int) -> None:
        self.child, self.waiting = child, False
        for n in self.held:
            self._send(n)

    def next_due(self, by: float) -> float:
        return min([by, *self.due.values()])

    def pass_on(self, t: float) -> None:
        for n, at in list(self.due.items()):
            if t >= at:
                del self.due[n]
                self._send(n)
