from __future__ import annotations

import signal

from dan.model.errors import ProcessError

PASS_ON_AFTER = 2.0  # seconds after an INT or QUIT to this process before it goes to a child still running


class ForwardSignals:
    """Passes the signals this process gets on to its child, so they reach the tool as they reached an exec'd one.
    TERM, HUP, USR1 and USR2 (the watchdog's sweep_queue TERMs a slot job's pid, which is this process) go on at once;
    one that comes before the child exists is held until `started`. A terminal's INT or QUIT already reaches the child
    through the process group, so passing it on at once would deliver it twice: it goes on only if the child is still
    running PASS_ON_AFTER seconds later, when the owner's loop calls `pass_on`. Construct it before starting the child:
    the handlers must be set first, and exec resets them in the child. One owner per process."""

    def __init__(self, ports) -> None:
        self.ports = ports
        self.child: int | None = None
        self.held: list[int] = []
        self.due: dict[int, float] = {}
        self.waiting = False

    def between(self) -> None:
        """The child has ended and this process waits before starting another: a signal now ends this process."""
        self.child, self.held, self.due, self.waiting = None, [], {}, True

    def receive(self, n: int, _frame: object) -> None:
        if self.waiting:
            raise SystemExit(128 + n)
        if n in (signal.SIGINT, signal.SIGQUIT):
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
        """The child exists: what was held goes to it now, and later signals go straight to it."""
        self.child, self.waiting = child, False
        for n in self.held:
            self._send(n)

    def next_due(self, by: float) -> float:
        """The earlier of `by` and the monotonic time the first waiting INT or QUIT is due."""
        return min([by, *self.due.values()])

    def pass_on(self, t: float) -> None:
        """Sends the child each INT or QUIT that is due at monotonic time t."""
        for n, at in list(self.due.items()):
            if t >= at:
                del self.due[n]
                self._send(n)
