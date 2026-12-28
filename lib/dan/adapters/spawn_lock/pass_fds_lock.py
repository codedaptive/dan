"""POSIX: the child inherits the locked descriptor and so shares its open file description."""
from collections.abc import Iterator
from contextlib import contextmanager


class PassFdsLock:
    @contextmanager
    def popen_options(self, fd: int, pass_fds: tuple[int, ...]) -> Iterator[dict[str, object]]:
        yield {"pass_fds": (*pass_fds, fd)}
