"""Commands use literal arguments. Callers needing a shell pass /bin/sh -c explicitly."""
from collections.abc import Sequence
from typing import Protocol

from dan.model.process import Capture, Result


class Proc(Protocol):
    def run(self, argv: Sequence[str], *, cwd: str | None = None, env: dict[str, str] | None = None,
            timeout: float | None = None, capture: Capture = "both", stdin: bytes | None = b"",
            new_session: bool = False, log: str | None = None) -> Result:
        """Return even a failed exit. None inherits cwd, environment or stdin. A log combines both streams."""
        ...

    def spawn_detached(self, argv: Sequence[str], *, cwd: str | None = None, env: dict[str, str] | None = None,
                       log: str | None = None, pass_fds: tuple[int, ...] = (), nice: int | None = None) -> int:
        """Start a new session with closed input. Append output to log or discard it."""
        ...

    def start_job(self, argv: Sequence[str], *, cwd: str | None = None, env: dict[str, str] | None = None,
                  new_session: bool = False, stream: bool = True, log: str | None = None,
                  nice: int | None = None, watch: bool = False) -> int:
        """Start a supervised job with inherited input. Drain merged lines before waiting, or inherit output."""
        ...

    def pump(self, pid: int, timeout: float) -> tuple[bool, list[tuple[int, bytes]]]:
        """Forward watched output and report open streams and chunks by destination (1 or 2)."""
        ...

    def close_output(self, pid: int) -> None: ...

    def read_line(self, pid: int) -> bytes:
        """Read one line of a streaming job, or empty bytes at EOF."""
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
