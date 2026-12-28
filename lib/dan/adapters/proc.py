"""Process boundary for buildq, land and sessions."""
from __future__ import annotations

import errno
import functools
import io
import os
import selectors
import signal
import struct
import subprocess
import sys
import tempfile
import threading
from contextlib import ExitStack, contextmanager, nullcontext, suppress

from dan.model.errors import ProcessError
from dan.model.signal_interrupt import SignalInterrupt
from dan.model.process import Result
from dan.paths.state_root import state_root
from dan.ports.parent_walk import parent_walk
from dan.ports.ps_survivor import PsSurvivor
from dan.ports.ps_table import ps_table

_REAP_GRACE_S = 2.0
_STREAMS = {
    "stderr": (2, 2),
    "both": (subprocess.PIPE, subprocess.PIPE),
    "merged": (subprocess.PIPE, subprocess.STDOUT),
    "stdout": (subprocess.PIPE, None),
    "inherit": (None, None),
    "discard": (subprocess.DEVNULL, subprocess.DEVNULL),
}


def _run_input(stack, stdin):
    if stdin is None:
        return None
    if not stdin:
        return subprocess.DEVNULL
    source = stack.enter_context(tempfile.TemporaryFile())
    source.write(stdin.encode("utf-8") if isinstance(stdin, str) else stdin)
    source.seek(0)
    return source


def _run_outputs(stack, capture, log, stdout_log, stderr_log):
    if stdout_log is not None:
        out, err = stack.enter_context(open(stdout_log, "wb")), subprocess.PIPE
    elif log is not None:
        out, err = stack.enter_context(open(log, "ab")), subprocess.STDOUT
    else:
        out, err = _STREAMS[capture]
    if stderr_log is not None:
        err = stack.enter_context(open(stderr_log, "wb"))
    return tuple(stack.enter_context(tempfile.TemporaryFile()) if stream == subprocess.PIPE else stream
                 for stream in (out, err))


def _captured(stream):
    if stream is None or isinstance(stream, int) or not stream.readable():
        return b""
    fd = stream.fileno()
    size = os.fstat(fd).st_size
    chunks = []
    offset = 0
    while offset < size and (chunk := os.pread(fd, size - offset, offset)):
        chunks.append(chunk)
        offset += len(chunk)
    return b"".join(chunks)


class ProcAdapter:
    def __init__(self, *, cpu_reader=None, runner=None, files=None, clock=None, home=None):
        self._survivor = (None if files is None or clock is None or home is None
                          else PsSurvivor(self, files, clock, state_root(home) / "ps-survivor.json"))
        self._runner = runner
        self._cpu_reader = cpu_reader
        self._children = {}
        self._jobs = {}
        self._streams = {}
        self._watched = {}

    def checked(self, argv, *, env=None):
        (self._runner or subprocess.run)(argv, env=env, check=True)

    def capture(self, argv, *, cwd=None, env=None):
        options = {}
        if cwd is not None:
            options["cwd"] = cwd
        if env is not None:
            options["env"] = env
        return (self._runner or subprocess.run)(argv, capture_output=True, text=True, **options)

    def run(self, argv, *, cwd=None, env=None, timeout=None, capture="both", stdin=b"", new_session=False,
            log=None, stdout_log: str | None = None, stderr_log: str | None = None) -> Result:
        group = {}
        if new_session:
            group["start_new_session"] = True
        elif timeout is not None:
            group["process_group"] = 0
        try:
            with ExitStack() as stack:
                out, err = _run_outputs(stack, capture, log, stdout_log, stderr_log)
                child = subprocess.Popen(argv, cwd=cwd, env=env, stdin=_run_input(stack, stdin),
                                         stdout=out, stderr=err, **group)
                try:
                    child.wait(timeout=timeout)
                except BaseException as e:
                    with suppress(ProcessLookupError, PermissionError):
                        if group:
                            try:
                                os.killpg(child.pid, signal.SIGKILL)
                            except PermissionError:
                                child.kill()
                        else:
                            child.kill()
                    try:
                        child.wait(timeout=_REAP_GRACE_S)
                    except subprocess.TimeoutExpired:
                        raise ProcessError(
                            f"child {child.pid} survived SIGKILL",
                            timeout=timeout if isinstance(e, subprocess.TimeoutExpired) else None,
                            output=_captured(out), stderr=_captured(err), pid=child.pid,
                        ) from e
                    if not isinstance(e, subprocess.TimeoutExpired):
                        raise
                    raise ProcessError(str(e), timeout=timeout, output=_captured(out), stderr=_captured(err)) from e
                return Result(child.returncode, _captured(out), _captured(err))
        except (OSError, ValueError, IndexError, KeyError, subprocess.SubprocessError) as e:
            raise ProcessError(str(e)) from e

    def spawn_detached(self, argv, *, cwd=None, env=None, log=None, pass_fds=(), nice=None):
        for pid in list(self._children):
            self._reap(pid)
        try:
            with open(log, "ab") if log is not None else nullcontext(subprocess.DEVNULL) as out:
                child = subprocess.Popen(argv, cwd=cwd, env=env, start_new_session=True, pass_fds=pass_fds,
                                         stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                         preexec_fn=None if nice is None else lambda: os.setpriority(os.PRIO_PROCESS, 0, nice))
        except (OSError, ValueError, IndexError, subprocess.SubprocessError) as e:
            raise ProcessError(str(e)) from e
        self._children[child.pid] = child
        return child.pid

    def start_job(self, argv, *, cwd=None, env=None, new_session=False, stream=True,
                  log=None, nice=None, watch=False):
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
                                         stdin=subprocess.DEVNULL if log else None, stdout=out, stderr=err,
                                         preexec_fn=None if nice is None else lambda: os.setpriority(os.PRIO_PROCESS, 0, nice))
        except (OSError, ValueError, IndexError, subprocess.SubprocessError) as e:
            for read, _ in channels:
                os.close(read)
            raise ProcessError(str(e)) from e
        finally:
            for _, write in channels:
                os.close(write)
        self._jobs[child.pid] = child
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
            raise SignalInterrupt(signum)

        with ExitStack() as restore:
            for signum in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
                previous = signal.signal(signum, interrupt)
                restore.callback(signal.signal, signum, previous)
            yield

    @contextmanager
    def held_signals(self, signums: tuple[int, ...]):
        previous = signal.pthread_sigmask(signal.SIG_BLOCK, signums)
        try:
            yield
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, previous)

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
        # A reader can still be draining buffered output after the child exits.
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
        try:
            (os.killpg if group else os.kill)(pid, sig)
        except (OSError, ValueError, OverflowError) as e:
            raise ProcessError(str(e)) from e

    def descendants(self, pid):
        _positive(pid)
        me = os.getpid()
        if pid == me:
            return []
        parents = ps_table(self, self._survivor)
        children = {}
        for child, parent in parents.items():
            children.setdefault(parent, []).append(child)
        ancestors = set(parent_walk(parents, me))
        below, stack, seen = [], [pid], {me, pid}
        while stack:
            for child in children.get(stack.pop(), ()):
                if child not in seen:
                    seen.add(child)
                    stack.append(child)
                    if child not in ancestors:
                        below.append(child)
        return below

    def ancestors(self, pid: int) -> list[int]:
        _positive(pid)
        return parent_walk(ps_table(self, self._survivor), pid)

    def ppid(self, pid: int) -> int | None:
        _positive(pid)
        if not self.pid_alive(pid):
            return None
        try:
            return ps_table(self, self._survivor).get(pid)
        except ProcessError:
            return None

    def kill_tree(self, pid, sig):
        _positive(pid)
        if pid == os.getpid():
            return
        try:
            targets = [*reversed(self.descendants(pid)), pid]
        except ProcessError as e:
            print(f"kill_tree {pid}: process table read failed ({' '.join(str(e).splitlines())}); "
                  "signalling the root only", file=sys.stderr)
            targets = [pid]
        for target in targets:
            try:
                os.kill(target, sig)
            except (ProcessLookupError, PermissionError):
                pass
            except (ValueError, OverflowError, OSError) as e:
                raise ProcessError(str(e)) from e

    def cpu_seconds(self, pid):
        return self._cpu_reader(pid) if self._cpu_reader and self.pid_alive(pid) else None

    def birth(self, pid):
        proc = _read_proc(pid) if type(pid) is int and pid > 0 else None
        return f"{proc[1]}.{proc[2]:06d}" if proc else None


def _positive(pid):
    if type(pid) is not int or pid <= 0:
        raise ProcessError("expected a positive pid")

# sysctl name for one process's struct kinfo_proc: CTL_KERN, KERN_PROC, KERN_PROC_PID.
_MIB = (1, 14, 1)
# Layout of struct kinfo_proc on macOS arm64: its size, kp_proc.p_un.p_starttime (a timeval at offset 0, read as
# tv_sec int64 and tv_usec int32), and kp_proc.p_stat (one byte at offset 36).
_KINFO_PROC_SIZE = 648
_STARTTIME = "qi"
_P_STAT_OFFSET = 36
_SZOMB = 5


@functools.cache
def _sysctl():
    """libc's sysctl with its argument types set, loaded once (pid_alive runs every 0.1 s)."""
    import ctypes.util
    sysctl = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True).sysctl
    sysctl.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_uint, ctypes.c_void_p,
                       ctypes.POINTER(ctypes.c_size_t), ctypes.c_void_p, ctypes.c_size_t]
    return sysctl


def _read_proc(pid: int) -> tuple[int, int, int] | None:
    """(p_stat, start in epoch seconds, microseconds) for `pid`, or None when the read fails in any way."""
    try:
        import ctypes
        mib = (ctypes.c_int * 4)(*_MIB, pid)
        buf = ctypes.create_string_buffer(_KINFO_PROC_SIZE)
        size = ctypes.c_size_t(_KINFO_PROC_SIZE)
        if _sysctl()(mib, 4, buf, ctypes.byref(size), None, 0) != 0 or size.value != _KINFO_PROC_SIZE:
            return None
        return buf.raw[_P_STAT_OFFSET], *struct.unpack_from(_STARTTIME, buf.raw, 0)
    # The contract's fallback covers every failure of the read: no libc, a missing symbol, a ctypes error.
    except Exception:
        return None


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
