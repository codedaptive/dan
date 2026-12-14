"""System Python 3.9 wiring for the slot client and ordinary tool supervisor."""
import contextlib
import os
import signal
import sys
from functools import cached_property
from pathlib import Path

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter


def expand(value):
    return Path(os.path.expanduser(value))


def report(message):
    print(message, file=sys.stderr, flush=True)


def ticket_suffix():
    import secrets
    return secrets.token_hex(3)


class LocalSlot:
    """Delay queue discovery until a call needs a turn, and Git until it needs a checkout."""

    def __init__(self, root, *, cpu_reader=None):
        self.root = root
        self.files, self.clock, self.proc = LocalFiles(), SystemClock(), ProcAdapter(cpu_reader=cpu_reader)
        self.env = dict(os.environ)
        self.home = Path.home()
        try:
            self.cwd = Path.cwd()
        except OSError:
            self.cwd = Path(".")  # Git discovery is best effort even when the caller's directory has gone.
        self.pid, self.uid, self.python = os.getpid(), os.getuid(), sys.executable
        self.ticket_suffix, self.expand, self.report = ticket_suffix, expand, report

    @cached_property
    def git(self):
        from dan.adapters.git import GitAdapter
        return GitAdapter(self.proc, self.files, env=self.env)

    @cached_property
    def launchd(self):
        from dan.adapters.launchd import Launchctl
        return Launchctl(self.proc, self.files, self.clock)

    @cached_property
    def rules(self):
        from codeteam_buildq_labels import buildq_labels
        from codeteam_settled_env import settled_env
        from dan.buildq.dependencies import SlotRules
        return SlotRules(settled_env, buildq_labels)


def exit_like_tool(ports, code: int):
    """Ends this process the way the tool ended: with its exit code, or, for a tool killed by signal N (code -N), by
    signal N too, as an exec'd tool would have died, and with 128+N only if that signal does not end it."""
    if code >= 0:
        sys.exit(code)
    with contextlib.suppress(OSError):  # SIGKILL takes no handler, so there is none to reset
        signal.signal(-code, signal.SIG_DFL)
    ports.proc.signal(ports.pid, -code)
    sys.exit(128 - code)


def tool_signals(ports):
    from dan.buildq.slot.forward_signals import ForwardSignals
    signals = ForwardSignals(ports)
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGUSR1, signal.SIGUSR2, signal.SIGINT, signal.SIGQUIT):
        signal.signal(sig, signals.receive)
    return signals
