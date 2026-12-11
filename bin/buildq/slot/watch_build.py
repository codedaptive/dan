"""watch_build: runs a gated xcodebuild as this process's child, copies its output through, and ends it when it hangs:
no output and the tree's CPU under the share codeteam_hang sets, for the silence limit. Its caller ends the process
(run_tool.py, or xcodebuild_watch.py for a call that holds no slot job)."""
import contextlib
import os
import pty
import signal
import subprocess
import termios
import time

import codeteam_hang
from codeteam_pid_alive import pid_alive

from buildq.kill_tree import kill_tree
from buildq.slot.descendants import descendants
from buildq.slot.forward_signals import ForwardSignals
from buildq.slot.output_copy import OutputCopy
from buildq.slot.silence_limit import silence_limit

KILL_AFTER = 10.0  # seconds from the hang's TERM to the KILL of what is still alive


def _channel(fd: int) -> tuple[int, int]:
    """(our read end, the child's end) for one of the child's streams: a pty when ours is a tty, so the child sees
    a tty as an exec'd tool would, with OPOST off so the terminal driver adds no CR to what we copy; else a pipe."""
    if not os.isatty(fd):
        return os.pipe()
    read, write = pty.openpty()
    attrs = termios.tcgetattr(write)
    attrs[1] &= ~termios.OPOST
    termios.tcsetattr(write, termios.TCSANOW, attrs)
    return read, write


def _end_hung(child: subprocess.Popen, args: list[str], copy: OutputCopy, silent: float, reason: str) -> int:
    """Says why on stderr, TERMs the child's tree and KILLs the child and every process that was below it when the
    TERM went out, if any outlives KILL_AFTER; 124, like timeout(1)."""
    scheme = args[args.index("-scheme") + 1] if "-scheme" in args[:-1] else "(no scheme)"
    line = (f"FAILED: {scheme}: xcodebuild printed nothing for {silent / 60:.1f} min ({reason}); "
            f"last output: {copy.last or 'none'}\n")
    os.write(2, ("" if copy.err_at_line_start else "\n").encode() + line.encode())
    tree = descendants(child.pid)
    kill_tree(child.pid, signal.SIGTERM)
    deadline = time.monotonic() + KILL_AFTER
    while (child.poll() is None or any(map(pid_alive, tree))) and time.monotonic() < deadline:
        copy.pump(0.1)
    if child.poll() is None:
        child.kill()
    for pid in filter(pid_alive, tree):
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.kill(pid, signal.SIGKILL)
    return 124


def watch_build(tool: str, args: list[str]) -> int:
    """Runs tool with args as a child in this process group (stdin inherited, so a terminal's Ctrl-C reaches it
    directly), passing on the signals this process gets (ForwardSignals), and returns its raw return code (minus the
    signal number when a signal killed it), or 124 after ending it for a hang."""
    channels = [_channel(fd) for fd in (1, 2)]
    signals = ForwardSignals()
    child = subprocess.Popen([tool, *args], stdout=channels[0][1], stderr=channels[1][1])
    signals.started(child)
    for _, write in channels:
        os.close(write)
    limit = silence_limit(os.environ)
    start = time.monotonic()
    watch = codeteam_hang.HangWatch(limit, codeteam_hang.settings(os.environ)[1], start)
    copy = OutputCopy({channels[0][0]: 1, channels[1][0]: 2}, watch)
    poll, next_sample = min(1.0, limit / 4), start
    while child.poll() is None:
        copy.pump(max(0.0, signals.next_due(next_sample) - time.monotonic()))
        t = time.monotonic()
        signals.pass_on(t)
        if t < next_sample:
            continue
        watch.sample(t, codeteam_hang.tree_cpu(child.pid))
        next_sample = t + poll
        if reason := watch.hung(t):
            return _end_hung(child, args, copy, t - watch.last_output, reason)
    copy.drain()
    return child.returncode
