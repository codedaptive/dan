"""Commands use literal arguments. Callers needing a shell pass /bin/sh -c explicitly."""
from collections.abc import Callable, Sequence
from typing import Protocol
from contextlib import AbstractContextManager

from dan.model.process import Capture, Result


class TextResult(Protocol):
    returncode: int
    stdout: str
    stderr: str


class Proc(Protocol):
    def checked(self, argv: Sequence[str], *, env: dict[str, str] | None = None) -> None:
        """Inherit all streams and raise CalledProcessError on a nonzero exit."""
        ...

    def capture(self, argv: Sequence[str], *, cwd: str | None = None,
                env: dict[str, str] | None = None) -> TextResult:
        """Inherit input, decode both outputs as text and retain OS start errors."""
        ...

    def run(self, argv: Sequence[str], *, cwd: str | None = None, env: dict[str, str] | None = None,
            timeout: float | None = None, capture: Capture = "both", stdin: bytes | None = b"",
            new_session: bool = False, log: str | None = None) -> Result:
        """Return even a failed exit. None inherits cwd, environment or stdin. A log combines both streams."""
        ...

    def spawn_detached(self, argv: Sequence[str], *, cwd: str | None = None, env: dict[str, str] | None = None,
                       log: str | None = None, pass_fds: tuple[int, ...] = (), nice: int | None = None,
                       lock: int | None = None) -> int:
        """Start a new session with closed input. Append output to log or discard it."""
        ...

    def start_job(self, argv: Sequence[str], *, cwd: str | None = None, env: dict[str, str] | None = None,
                  new_session: bool = False, stream: bool = True, log: str | None = None,
                  nice: int | None = None, watch: bool = False, new_group: bool = False,
                  stdin_null: bool = False) -> int:
        """Drain merged lines through EOF even after wait, inherit output, or watch separate channels.
        A log closes input and combines streams; stdin_null closes input. new_group makes the child lead
        its own process group, so an interrupt to that group reaches it and its children only."""
        ...

    def pump(self, pid: int, timeout: float) -> tuple[bool, list[tuple[int, bytes]]]:
        """Forward watched output and report open streams and chunks by destination (1 or 2)."""
        ...

    def close_output(self, pid: int) -> None: ...

    def read_output(self, pid: int) -> bytes:
        """Collect the entire merged stream as bytes instead of reading lines. Consume it exactly once."""
        ...

    def read_line(self, pid: int) -> bytes:
        """Read UTF-8 with replacement and universal newlines as bytes, or empty bytes at EOF."""
        ...

    def interrupt_on_term(self) -> AbstractContextManager[None]:
        """Raise KeyboardInterrupt on SIGTERM in this scope, restoring the previous handler on exit."""
        ...

    def pump_lines(self, pid: int, receive: Callable[[bytes], None]) -> Callable[[float], None]:
        """Deliver merged lines while the caller supervises the job. Return a bounded join operation."""
        ...

    def wait(self, pid: int, *, timeout: float | None = None) -> int | None:
        """Collect a supervised job's exit once. A timeout returns None and leaves the job running."""
        ...

    def pid_alive(self, pid: int, *, started: float | None = None) -> bool:
        """Reject invalid pids, zombies and known reuse since the caller's epoch second."""
        ...

    def signal(self, pid: int, sig: int, *, group: bool = False) -> None: ...
    def descendants(self, pid: int) -> list[int]:
        """Snapshot descendants before a signal can orphan them, excluding the caller's own subtree."""
        ...

    def kill_tree(self, pid: int, sig: int) -> None:
        """Signal children first, excluding the runner and its subtree. Ignore gone or inaccessible targets."""
        ...

    def cpu_seconds(self, pid: int) -> float | None:
        """Own and reaped-child CPU time. An unavailable reading is unknown."""
        ...

    def birth(self, pid: int) -> str | None:
        """Return seconds.microseconds for a readable process, otherwise None."""
        ...

    def command(self, pid: int) -> str | None:
        """Return the command line of a running, readable process, otherwise None."""
        ...

    def cwd(self, pid: int) -> str | None:
        """Return the working directory of a running, readable process, otherwise None."""
        ...

    def pgid(self, pid: int) -> int | None:
        """Return the process group of a running process, None when gone or the pid is invalid.
        Raise ProcessError where the OS has no process groups (Windows)."""
        ...

    def parent(self, pid: int) -> int | None:
        """Return the parent pid, None when the process is gone or the pid is invalid."""
        ...

    def cwds(self) -> dict[int, str | None]:
        """Map every running process to its working directory, None where unreadable. Raise if the list is."""
        ...

    def children(self, pid: int) -> list[int]:
        """List direct children only."""
        ...

    def find(self, text: str) -> list[int]:
        """List readable processes whose command line contains text, excluding the caller."""
        ...
