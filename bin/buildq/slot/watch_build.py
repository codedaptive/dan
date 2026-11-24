"""watch_build: runs a gated xcodebuild as this process's child, copies its output through, and ends it when it hangs:
no output and the tree's CPU under the share codeteam_hang sets, for the silence limit."""
import errno
import os
import pty
import selectors
import signal
import subprocess
import termios
import time

import codeteam_hang

from buildq.runner.kill_tree import kill_tree
from buildq.slot.silence_limit import silence_limit

KILL_AFTER = 10.0  # seconds from the hang's TERM to the KILL of what is still alive
DRAIN = 0.5  # seconds to copy what remains once the child exits: a grandchild may hold the pipe open far longer
CHUNK = 65536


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


def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        view = view[os.write(fd, view):]


class _Copy:
    """Copies each chunk of the child's streams to fd 1 or 2 as it arrives, telling the watch, and keeps the last
    non-empty line and whether stderr's last byte was a newline."""

    def __init__(self, reads: dict[int, int], watch: codeteam_hang.HangWatch):
        self.sel = selectors.DefaultSelector()
        for fd, out in reads.items():
            self.sel.register(fd, selectors.EVENT_READ, out)
        self.watch = watch
        self.carry = dict.fromkeys(reads, b"")
        self.last: str | None = None
        self.err_at_line_start = True

    def pump(self, timeout: float) -> None:
        for key, _ in self.sel.select(timeout):
            try:
                data = os.read(key.fd, CHUNK)
            except OSError as e:
                if e.errno != errno.EIO:  # a pty reads EIO once the child's side is closed
                    raise
                data = b""
            if not data:
                self.sel.unregister(key.fd)
                os.close(key.fd)
                continue
            self.watch.output(time.monotonic())
            try:
                _write_all(key.data, data)
            except BrokenPipeError:
                # The caller stopped reading: close this stream so the child's next write fails as it would have
                # with the tool exec'd, and keep watching the other.
                self.sel.unregister(key.fd)
                os.close(key.fd)
                continue
            buf = self.carry[key.fd] + data
            lines = [line.strip() for line in buf.decode(errors="replace").splitlines() if line.strip()]
            self.last = lines[-1] if lines else self.last
            self.carry[key.fd] = buf[buf.rfind(b"\n") + 1:][-CHUNK:]
            if key.data == 2:
                self.err_at_line_start = data.endswith(b"\n")

    def drain(self) -> None:
        deadline = time.monotonic() + DRAIN
        while self.sel.get_map() and (left := deadline - time.monotonic()) > 0:
            self.pump(left)


def _end_hung(child: subprocess.Popen, args: list[str], copy: _Copy, silent: float, reason: str) -> int:
    """Says why on stderr, TERMs the child's tree and KILLs it if it outlives KILL_AFTER; 124, like timeout(1)."""
    scheme = args[args.index("-scheme") + 1] if "-scheme" in args[:-1] else "(no scheme)"
    line = (f"FAILED: {scheme}: xcodebuild printed nothing for {silent / 60:.1f} min ({reason}); "
            f"last output: {copy.last or 'none'}\n")
    os.write(2, ("" if copy.err_at_line_start else "\n").encode() + line.encode())
    kill_tree(child.pid, signal.SIGTERM)
    deadline = time.monotonic() + KILL_AFTER
    while child.poll() is None and time.monotonic() < deadline:
        copy.pump(0.1)
    if child.returncode is None:
        kill_tree(child.pid, signal.SIGKILL)
    return 124


def _exit_status(code: int) -> int:
    """The child's exit code; a child killed by signal N kills this process by N too, as an exec'd tool would
    have died, and 128+N only if that signal does not end it."""
    if code >= 0:
        return code
    signal.signal(-code, signal.SIG_DFL)
    os.kill(os.getpid(), -code)
    return 128 - code


def watch_build(tool: str, args: list[str]) -> int:
    """Runs tool with args as a child in this process group (stdin inherited, so a terminal's Ctrl-C reaches it
    directly) and returns its exit status, or 124 after ending it for a hang."""
    channels = [_channel(fd) for fd in (1, 2)]
    # The watchdog's sweep_queue TERMs the slot job's pid, which is this process: TERM and HUP are passed on, and
    # one that comes before the child exists is held and passed on once it does (exec resets the handlers in the
    # child). SIGINT already reaches the child through the process group; SIG_IGN is set only after the start,
    # because an exec'd child would inherit it.
    held, child = [], None
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, lambda n, _: child.send_signal(n) if child else held.append(n))
    child = subprocess.Popen([tool, *args], stdout=channels[0][1], stderr=channels[1][1])
    for n in held:
        child.send_signal(n)
    for _, write in channels:
        os.close(write)
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    limit = silence_limit(os.environ)
    start = time.monotonic()
    watch = codeteam_hang.HangWatch(limit, codeteam_hang.settings(os.environ)[1], start)
    copy = _Copy({channels[0][0]: 1, channels[1][0]: 2}, watch)
    poll, next_sample = min(1.0, limit / 4), start
    while child.poll() is None:
        copy.pump(max(0.0, next_sample - time.monotonic()))
        t = time.monotonic()
        if t < next_sample:
            continue
        watch.sample(t, codeteam_hang.tree_cpu(child.pid))
        next_sample = t + poll
        if reason := watch.hung(t):
            return _end_hung(child, args, copy, t - watch.last_output, reason)
    copy.drain()
    return _exit_status(child.returncode)
