import errno
import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from dan.failures.append_fault import append_fault
from dan.failures.raise_repeated_fault import raise_repeated_fault
from dan.model.dan_version import dan_version
from dan.model.errors import FileError
from dan.model.files import FilePath
from dan.model.lock_wait_bound import LOCK_WAIT_BOUND


def _holder_pid(text: str) -> int | None:
    try:
        holder = json.loads(text)
    except (ValueError, RecursionError):
        return None
    if isinstance(holder, dict) and type(holder.get("pid")) is int:
        return holder["pid"]
    return None


@contextmanager
def bounded_lock(files, clock, path: FilePath, *, log: FilePath, bound: float = LOCK_WAIT_BOUND,
                 mode: int = 0o600, follow: bool = True, truncate: bool = False,
                 orchestrator: str | None = None, team: str | None = None,
                 send: Callable[[str, str], object] | None = None) -> Iterator[int]:
    if truncate and not follow:
        raise ValueError("truncate requires a writable, following lock")
    start = clock.monotonic()
    token = files.lock(path, timeout=bound, mode=mode, follow=follow)
    if token is None:
        elapsed = clock.monotonic() - start
        try:
            text = files.read_text(path, errors="replace")
        except FileError:
            text = ""
        pid = _holder_pid(text)
        tool = "ccdan"
        reason = "lock-wait"
        try:
            append_fault(files, clock, log, tool=tool, version=dan_version(), reason=reason,
                         folder=str(path) if pid is None else f"{path} pid {pid}", minutes_lost=elapsed / 60,
                         lock_bound=max(bound - elapsed, 0))
        except OSError:
            pass
        else:
            if orchestrator is not None and send is not None:
                try:
                    raise_repeated_fault(files, clock, log, reason, orchestrator, send, tool=tool, team=team)
                except Exception:
                    pass
        raise FileError(errno.ETIMEDOUT, f"Lock still held after {bound:g} seconds", str(path))
    try:
        if truncate:
            files.write_locked(token, b"")
        yield token
    finally:
        files.unlock(token)
