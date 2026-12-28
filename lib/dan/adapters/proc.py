"""Process boundary for buildq, land and sessions."""
from __future__ import annotations

import errno
import io
import os
import selectors
import signal
import subprocess
import threading
from contextlib import contextmanager, nullcontext, suppress

from dan.adapters.proc_os.group_options import group_options
from dan.adapters.proc_os.interrupts_group import interrupts_group
from dan.adapters.proc_os.proc_posix import _SZOMB, PosixQueries, _read_proc
from dan.adapters.proc_os.proc_queries import ProcQueries
from dan.adapters.spawn_lock.lock_handover import LockHandover
from dan.adapters.spawn_lock.platform_spawn_lock import platform_spawn_lock
from dan.model.errors import ProcessError
from dan.model.kill_signal import kill_signal
from dan.model.process import Result

_DRAIN_SECONDS = 2.0
_STREAMS = {
    "stderr": (2, 2),
    "both": (subprocess.PIPE, subprocess.PIPE),
    "merged": (subprocess.PIPE, subprocess.STDOUT),
    "stdout": (subprocess.PIPE, None),
    "inherit": (None, None),
    "discard": (subprocess.DEVNULL, subprocess.DEVNULL),
}


class ProcAdapter(ProcQueries):
    def __init__(self, *, cpu_reader=None, runner=None, windows=None, files=None):
        if windows is None and os.name == "nt":
            from dan.adapters.proc_os.kernel32 import Kernel32
            windows = Kernel32()
        if windows is None:
            self._windows, self._queries = None, PosixQueries(self.run)
        else:
            from dan.adapters.proc_os.proc_windows import WindowsProcesses
            self._windows = self._queries = WindowsProcesses(windows)
        self._runner = runner
        self._cpu_reader = cpu_reader
        self._children = {}
        self._jobs = {}
        self._group_leaders = set()
        self._streams = {}
        self._watched = {}
        self._handover = LockHandover(None if files is None else files.lock_descriptor, platform_spawn_lock())

    def checked(self, argv, *, env=None):
        (self._runner or subprocess.run)(argv, env=env, check=True)

    def capture(self, argv, *, cwd=None, env=None):
        options = {}
        if cwd is not None:
            options["cwd"] = cwd
        if env is not None:
            options["env"] = env
        return (self._runner or subprocess.run)(argv, capture_output=True, text=True, **options)

    def run(self, argv, *, cwd=None, env=None, timeout=None, capture="both", stdin=b"", new_session=False, log=None):
        try:
            with open(log, "ab") if log is not None else nullcontext() as stream:
                out, err = (stream, subprocess.STDOUT) if stream else _STREAMS[capture]
                child = subprocess.Popen(argv, cwd=cwd, env=env, stdin=None if stdin is None else subprocess.PIPE,
                                         stdout=out, stderr=err, start_new_session=new_session)
                return self._collect(child, stdin, timeout)
        except (OSError, ValueError, IndexError, KeyError) as e:
            raise ProcessError(str(e)) from e

    def _collect(self, child, stdin, timeout):
        try:
            output, errors = child.communicate(stdin, timeout=timeout)
        except subprocess.TimeoutExpired as e:
            output, errors = self._end_expired(child)
            raise ProcessError(str(e), timeout=timeout, output=output or b"", stderr=errors or b"") from e
        except BaseException:
            child.kill()
            _release(child)
            raise
        return Result(child.returncode, output or b"", errors or b"")

    def _end_expired(self, child):
        with suppress(ProcessError, OSError):
            self.kill_tree(child.pid, kill_signal())
        child.kill()
        try:
            return child.communicate(timeout=_DRAIN_SECONDS)
        except subprocess.TimeoutExpired as held:
            _release(child)
            return held.output, held.stderr

    def spawn_detached(self, argv, *, cwd=None, env=None, log=None, pass_fds=(), nice=None, lock=None):
        for pid in list(self._children):
            self._reap(pid)
        try:
            with (self._handover.popen_options(lock, pass_fds) as handed,
                  open(log, "ab") if log is not None else nullcontext(subprocess.DEVNULL) as out):
                child = subprocess.Popen(argv, cwd=cwd, env=env, start_new_session=True, **handed,
                                         stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                         preexec_fn=None if nice is None else lambda: os.setpriority(os.PRIO_PROCESS, 0, nice))
        except (OSError, ValueError, IndexError, subprocess.SubprocessError) as e:
            raise ProcessError(str(e)) from e
        self._children[child.pid] = child
        return child.pid

    def start_job(self, argv, *, cwd=None, env=None, new_session=False, stream=True,
                  log=None, nice=None, watch=False, new_group=False, stdin_null=False):
        channels = []
        try:
            if watch:
                for fd in (1, 2):
                    channels.append(_channel(fd))
            with open(log, "ab", opener=_private_log) if log else nullcontext() as dest:
                out, err = ((channels[0][1], channels[1][1]) if watch else
                            (dest, subprocess.STDOUT) if dest else
                            (subprocess.PIPE, subprocess.STDOUT) if stream else (None, None))
                child = subprocess.Popen(argv, cwd=cwd, env=env, start_new_session=new_session,
                                         **group_options(self._windows is not None, new_group, new_session),
                                         stdin=subprocess.DEVNULL if log or stdin_null else None, stdout=out, stderr=err,
                                         preexec_fn=None if nice is None else lambda: os.setpriority(os.PRIO_PROCESS, 0, nice))
        except (OSError, ValueError, IndexError, subprocess.SubprocessError) as e:
            for read, _ in channels:
                os.close(read)
            raise ProcessError(str(e)) from e
        finally:
            for _, write in channels:
                os.close(write)
        self._jobs[child.pid] = child
        if new_group:
            self._group_leaders.add(child.pid)
        if watch:
            selector = self._watched[child.pid] = selectors.DefaultSelector()
            for target, (read, _) in enumerate(channels, 1):
                selector.register(read, selectors.EVENT_READ, target)
        elif child.stdout is not None:
            self._streams[child.pid] = io.TextIOWrapper(child.stdout, encoding="utf-8", errors="replace")
        return child.pid

    def close_output(self, pid):
        selector = self._watched.pop(pid)
        for key in list(selector.get_map().values()):
            os.close(key.fd)
        selector.close()

    def pump(self, pid, timeout):
        selector = self._watched[pid]
        chunks = []
        for key, _ in selector.select(timeout):
            try:
                data = os.read(key.fd, 65536)
            except OSError as e:
                if e.errno != errno.EIO:
                    raise
                data = b""
            if data:
                try:
                    _write_all(key.data, data)
                except BrokenPipeError:
                    pass
                else:
                    chunks.append((key.data, data))
                    continue
            selector.unregister(key.fd)
            os.close(key.fd)
        return bool(selector.get_map()), chunks

    def read_output(self, pid):
        stream = self._streams.pop(pid, None)
        if stream is None:
            raise ProcessError("no streaming job")
        try:
            with stream:
                return stream.buffer.read()
        except OSError as error:
            raise ProcessError(str(error)) from error

    def read_line(self, pid):
        stream = self._streams.get(pid)
        if stream is None:
            raise ProcessError("no streaming job")
        try:
            line = stream.readline()
            if not line:
                self._streams.pop(pid).close()
            return line.encode("utf-8")
        except OSError as e:
            raise ProcessError(str(e)) from e

    @contextmanager
    def interrupt_on_term(self):
        def interrupt(signum, frame):
            raise KeyboardInterrupt()

        previous = signal.signal(signal.SIGTERM, interrupt)
        try:
            yield
        finally:
            signal.signal(signal.SIGTERM, previous)

    def pump_lines(self, pid, receive):
        def pump():
            while line := self.read_line(pid):
                receive(line)

        thread = threading.Thread(target=pump, daemon=True)
        thread.start()
        return thread.join

    def wait(self, pid, *, timeout=None):
        child = self._jobs.get(pid)
        if child is None:
            raise ProcessError("unknown job")
        try:
            code = child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None
        except OSError as e:
            raise ProcessError(str(e)) from e
        del self._jobs[pid]
        self._group_leaders.discard(pid)
        return code

    def _reap(self, pid):
        child = self._children.get(pid)
        if child is not None and child.poll() is not None:
            self._children.pop(pid, None)
            return True
        return False

    def pid_alive(self, pid, *, started=None):
        if type(pid) is not int or pid <= 0 or self._reap(pid):
            return False
        job = self._jobs.get(pid)
        if job is not None and job.poll() is not None:
            return False
        if self._windows:
            return self._windows.pid_alive(pid, started)
        try:
            os.kill(pid, 0)
        except (ProcessLookupError, OverflowError):
            return False
        except PermissionError:
            pass
        proc = _read_proc(pid)
        if proc is None:
            return True
        state, start, _ = proc
        return state != _SZOMB and (started is None or start <= int(started))

    def signal(self, pid, sig, *, group=False):
        _positive(pid)
        interrupt = interrupts_group(self._windows is not None, self._group_leaders, pid, sig)
        if group and self._windows and not interrupt:
            for target in reversed(self.descendants(pid)):
                self._signal_if_present(target, sig)
        try:
            if interrupt:
                self._windows.interrupt(pid)
            else:
                (self._windows.terminate if self._windows else os.killpg if group else os.kill)(pid, sig)
        except (OSError, ValueError, OverflowError) as e:
            raise ProcessError(str(e)) from e

    def descendants(self, pid):
        _positive(pid)
        me = os.getpid()
        if pid == me:
            return []
        parents = {}
        children = {}
        for child, parent in self._queries.table():
            parents[child] = parent
            children.setdefault(parent, []).append(child)
        ancestors, p = set(), me
        while parents.get(p, 0) > 0 and parents[p] not in ancestors:
            p = parents[p]
            ancestors.add(p)
        below, stack, seen = [], [pid], {me, pid}
        while stack:
            for child in children.get(stack.pop(), ()):
                if child not in seen:
                    seen.add(child)
                    stack.append(child)
                    if child not in ancestors:
                        below.append(child)
        return below

    def kill_tree(self, pid, sig):
        _positive(pid)
        if pid == os.getpid():
            return
        for target in [*reversed(self.descendants(pid)), pid]:
            self._signal_if_present(target, sig)

    def _signal_if_present(self, pid, sig):
        try:
            (self._windows.terminate if self._windows else os.kill)(pid, sig)
        except (ProcessLookupError, PermissionError):
            pass
        except (ValueError, OverflowError, OSError) as e:
            raise ProcessError(str(e)) from e

    def cpu_seconds(self, pid):
        return self._cpu_reader(pid) if self._cpu_reader and self.pid_alive(pid) else None

    def birth(self, pid):
        if type(pid) is not int or pid <= 0:
            return None
        if self._windows:
            return self._windows.birth(pid)
        proc = _read_proc(pid)
        return f"{proc[1]}.{proc[2]:06d}" if proc else None

    def command(self, pid):
        return self._queries.command(pid) if self.pid_alive(pid) else None

    def cwd(self, pid):
        return self._queries.cwd(pid) if self.pid_alive(pid) else None

    def children(self, pid):
        if type(pid) is not int or pid <= 0:
            return []
        return [child for child, parent in self._queries.table() if parent == pid]

    def find(self, text):
        return self._queries.find(text)


def _release(child):
    for pipe in (child.stdin,) if os.name == "nt" else (child.stdin, child.stdout, child.stderr):
        if pipe:
            pipe.close()
    with suppress(subprocess.TimeoutExpired):
        child.wait(timeout=_DRAIN_SECONDS)


def _positive(pid):
    if type(pid) is not int or pid <= 0:
        raise ProcessError("expected a positive pid")


def _private_log(path, flags):
    return os.open(path, flags, 0o600)


def _channel(fd: int) -> tuple[int, int]:
    """(our read end, the child's end) for one of the child's streams: a pty when ours is a tty, so the child sees
    a tty as an exec'd tool would, with OPOST off so the terminal driver adds no CR to what we copy; else a pipe."""
    if not os.isatty(fd):
        return os.pipe()
    import pty
    import termios
    read, write = pty.openpty()
    attrs = termios.tcgetattr(write)
    attrs[1] &= ~termios.OPOST
    termios.tcsetattr(write, termios.TCSANOW, attrs)
    return read, write


def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        view = view[os.write(fd, view):]
