"""Turn an optional Files lock token into the Popen options that hand its descriptor to a child."""
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from dan.adapters.spawn_lock.pass_fds_lock import PassFdsLock
from dan.model.errors import ProcessError


class LockHandover:
    def __init__(self, lock_descriptor: Callable[[int], int] | None, platform: PassFdsLock | None):
        self._lock_descriptor = lock_descriptor
        self._platform = platform

    @contextmanager
    def popen_options(self, token: int | None, pass_fds: tuple[int, ...]) -> Iterator[dict[str, object]]:
        if token is None:
            yield {"pass_fds": pass_fds}
            return
        if self._platform is None:
            raise ProcessError(f"Handing lock {token} to a child is not supported on this platform")
        if self._lock_descriptor is None:
            raise ProcessError(f"No Files to hand over lock {token}")
        try:
            fd = self._lock_descriptor(token)
        except KeyError as e:
            raise ProcessError(f"Unknown lock token {token}") from e
        with self._platform.popen_options(fd, pass_fds) as options:
            yield options
