"""In-memory process table. Install small programs, not responses keyed by argv."""
import io
from contextlib import contextmanager
import signal
from collections.abc import Callable
from dataclasses import dataclass

from dan.fakes.clock import FakeClock
from dan.fakes.lock_loan import LockLoan
from dan.fakes.proc_queries import FakeProcQueries
from dan.model.errors import ProcessError
from dan.model.kill_signal import kill_signal
from dan.model.platform_signals import platform_signals
from dan.model.process import Result


@dataclass(frozen=True)
class Invocation:
    argv: tuple[str, ...]
    cwd: str
    env: dict[str, str]
    stdin: bytes
    new_session: bool
    pass_fds: tuple[int, ...] = ()
    nice: int | None = None
    lock: int | None = None
    new_group: bool = False
    stdin_null: bool = False


@dataclass
class Process:
    invocation: Invocation
    started_us: int
    parent: int
    group: int
    ends: float
    exit_signal: int | None = None
    cpu: float = 0.0


class FakeProc(FakeProcQueries):
    def __init__(self, clock: FakeClock, *, cwd="/", env=None, files=None):
        self.files = files
        self.folder = cwd
        self.env = dict(env or {})
        self.clock = clock
        self.programs: dict[str, Callable[[Invocation], tuple[float, Result]]] = {}
        self.processes: dict[int, Process] = {}
        self._jobs: dict[int, int] = {}
        self._loans: dict[int, LockLoan] = {}
        self._streams: dict[int, io.TextIOWrapper] = {}
        self.line_interval: dict[str, float] = {}
        self.interrupting = False
        self._watched = {}
        self.forwarded = []
        self.denied = set()
        self.logs: dict[str, bytes] = {}

    def _start(self, argv, cwd, env, stdin, session, log, pass_fds=(), nice=None, lock=None,
               new_group=False, stdin_null=False):
        if not argv or argv[0] not in self.programs:
            raise ProcessError(f"cannot start {argv!r}")
        request = Invocation(tuple(argv), self.folder if cwd is None else cwd, dict(self.env if env is None else env),
                             stdin or b"", session, pass_fds, nice, lock, new_group, stdin_null)
        duration, result = self.programs[argv[0]](request)
        pid = 100 + len(self.processes)
        self.processes[pid] = Process(request, self.clock.now_ns() // 1000, 1, pid if session or new_group else 1,
                                      self.clock.monotonic() + duration)
        if log is not None:
            if self.files is None:
                self.logs[log] = self.logs.get(log, b"") + result.stdout + result.stderr
            else:
                self.files.append(log, result.stdout + result.stderr, mode=0o600)
        return pid, duration, result

    def checked(self, argv, *, env=None):
        from subprocess import CalledProcessError
        if not argv or argv[0] not in self.programs:
            raise FileNotFoundError(argv[0] if argv else "")
        result = self.run(argv, env=env, capture="inherit", stdin=None)
        if result.returncode:
            raise CalledProcessError(result.returncode, argv)

    def capture(self, argv, *, cwd=None, env=None):
        from types import SimpleNamespace
        from dan.model.files import record_text
        if not argv or argv[0] not in self.programs:
            raise FileNotFoundError(argv[0] if argv else "")
        result = self.run(argv, cwd=cwd, env=env, stdin=None)
        return SimpleNamespace(returncode=result.returncode, stdout=record_text(result.stdout, "strict"),
                               stderr=record_text(result.stderr, "strict"))

    def run(self, argv, *, cwd=None, env=None, timeout=None, capture="both", stdin=b"", new_session=False, log=None):
        pid, duration, result = self._start(argv, cwd, env, stdin, new_session, log)
        if log is not None or capture in ("discard", "inherit", "stderr"):
            result = Result(result.returncode)
        elif capture == "merged":
            result = Result(result.returncode, result.stdout + result.stderr)
        elif capture == "stdout":
            result = Result(result.returncode, result.stdout)
        elif capture != "both":
            raise ProcessError(f"unknown capture mode {capture}")
        if timeout is not None and duration > timeout:
            self.clock.sleep(timeout)
            self.kill_tree(pid, kill_signal())
            raise ProcessError(f"{argv} timed out", timeout=timeout, output=result.stdout, stderr=result.stderr)
        self.clock.sleep(duration)
        return result

    def spawn_detached(self, argv, *, cwd=None, env=None, log=None, pass_fds=(), nice=None, lock=None):
        loan = LockLoan.borrow(self.files, lock)
        pid, duration, _ = self._start(argv, cwd, env, b"", True, log, pass_fds, nice, lock)
        if loan is not None:
            self._loans[pid] = loan
            loan.begin(self.clock, duration)
        return pid

    def start_job(self, argv, *, cwd=None, env=None, new_session=False, stream=True,
                  log=None, nice=None, watch=False, new_group=False, stdin_null=False):
        pid, _, result = self._start(argv, cwd, env, None, new_session, log, nice=nice, new_group=new_group,
                                     stdin_null=stdin_null)
        if watch:
            self._watched[pid] = [(i, data) for i, data in enumerate((result.stdout, result.stderr), 1) if data]
        output = io.BytesIO(result.stdout + result.stderr) if stream and log is None and not watch else None
        self._jobs[pid] = result.returncode
        if output is not None:
            self._streams[pid] = io.TextIOWrapper(output, encoding="utf-8", errors="replace")
        return pid

    def pump(self, pid, timeout):
        chunks, self._watched[pid] = self._watched[pid], []
        if not chunks and self.pid_alive(pid):
            self.clock.sleep(min(timeout, self.processes[pid].ends - self.clock.monotonic()))
        self.forwarded.extend(chunks)
        return self.pid_alive(pid), chunks

    def close_output(self, pid):
        del self._watched[pid]

    def read_output(self, pid):
        stream = self._streams.pop(pid, None)
        if stream is None:
            raise ProcessError("no streaming job")
        with stream:
            return stream.buffer.getvalue()

    def read_line(self, pid):
        if pid not in self._streams:
            raise ProcessError("no streaming job")
        line = self._streams[pid].readline()
        if not line:
            self._streams.pop(pid).close()
        return line.encode("utf-8")

    @contextmanager
    def interrupt_on_term(self):
        previous = self.interrupting
        self.interrupting = True
        try:
            yield
        finally:
            self.interrupting = previous

    def terminate_self(self):
        if self.interrupting:
            raise KeyboardInterrupt()
        raise SystemExit(-signal.SIGTERM)

    def pump_lines(self, pid, receive):
        child = self.processes[pid]
        interval = self.line_interval.get(child.invocation.argv[0], 0)
        delay = 0
        while line := self.read_line(pid):
            if delay:
                self.clock.call_later(delay, lambda data=line: receive(data) if child.exit_signal is None else None)
            else:
                receive(line)
            delay += interval

        def join(timeout):
            self.clock.sleep(min(timeout, max(0, child.ends - self.clock.monotonic())))

        return join

    def wait(self, pid, *, timeout=None):
        if pid not in self._jobs:
            raise ProcessError("unknown job")
        child = self.processes[pid]
        if timeout is not None and self.clock.monotonic() + timeout < child.ends:
            self.clock.sleep(timeout)
            return None
        self.clock.sleep(max(0, child.ends - self.clock.monotonic()))
        code = self._jobs.pop(pid)
        return -child.exit_signal if child.exit_signal else code

    def pid_alive(self, pid, *, started=None):
        proc = self.processes.get(pid) if type(pid) is int and pid > 0 else None
        return bool(proc and proc.ends > self.clock.monotonic()
                    and (started is None or proc.started_us // 1_000_000 <= int(started)))

    def signal(self, pid, sig, *, group=False):
        targets = [p for p, child in self.processes.items()
                   if (child.group if group else p) == pid and self.pid_alive(p)]
        if pid in self.denied or not targets or sig not in signal.valid_signals() | {0}:
            raise ProcessError("invalid process or signal")
        if sig in platform_signals("SIGTERM", "SIGKILL", "SIGINT", "SIGHUP", "SIGBREAK"):
            for target in targets:
                child = self.processes[target]
                child.ends = self.clock.monotonic()
                child.exit_signal = sig
                if target in self._loans:
                    self._loans.pop(target).end()

    def descendants(self, pid):
        if type(pid) is not int or pid <= 0:
            raise ProcessError("expected a positive pid")
        below, pending, seen = [], [pid], {pid}
        while pending:
            parent = pending.pop()
            for other, child in self.processes.items():
                if child.parent == parent and other not in seen and self.pid_alive(other):
                    seen.add(other)
                    below.append(other)
                    pending.append(other)
        return below

    def kill_tree(self, pid, sig):
        for target in [*reversed(self.descendants(pid)), pid]:
            if self.pid_alive(target) and target not in self.denied:
                self.signal(target, sig)

    def cpu_seconds(self, pid):
        return self.processes[pid].cpu if self.pid_alive(pid) else None

    def birth(self, pid):
        if not self.pid_alive(pid):
            return None
        seconds, micros = divmod(self.processes[pid].started_us, 1_000_000)
        return f"{seconds}.{micros:06d}"
