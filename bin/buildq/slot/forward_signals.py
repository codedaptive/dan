from __future__ import annotations

import signal
import subprocess
import time

PASS_ON_AFTER = 2.0  # seconds after an INT or QUIT to this process before it goes to a child still running


class ForwardSignals:
    """Passes the signals this process gets on to its child, so they reach the tool as they reached an exec'd one.
    TERM, HUP, USR1 and USR2 (the watchdog's sweep_queue TERMs a slot job's pid, which is this process) go on at once;
    one that comes before the child exists is held until `started`. A terminal's INT or QUIT already reaches the child
    through the process group, so passing it on at once would deliver it twice: it goes on only if the child is still
    running PASS_ON_AFTER seconds later, when the owner's loop calls `pass_on`. Construct it before starting the child:
    the handlers must be set first, and exec resets them in the child. One owner per process."""

    def __init__(self) -> None:
        self.child: subprocess.Popen | None = None
        self.held: list[int] = []
        self.due: dict[int, float] = {}
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGUSR1, signal.SIGUSR2):
            signal.signal(sig, self._now)
        for sig in (signal.SIGINT, signal.SIGQUIT):
            signal.signal(sig, lambda n, _: self.due.setdefault(n, time.monotonic() + PASS_ON_AFTER))

    def _now(self, n: int, _frame: object) -> None:
        if self.child:
            self.child.send_signal(n)
        else:
            self.held.append(n)

    def started(self, child: subprocess.Popen) -> None:
        """The child exists: what was held goes to it now, and later signals go straight to it."""
        self.child = child
        for n in self.held:
            child.send_signal(n)

    def next_due(self, by: float) -> float:
        """The earlier of `by` and the monotonic time the first waiting INT or QUIT is due."""
        return min([by, *self.due.values()])

    def pass_on(self, t: float) -> None:
        """Sends the child each INT or QUIT that is due at monotonic time t."""
        for n, at in list(self.due.items()):
            if t >= at:
                del self.due[n]
                self.child.send_signal(n)
