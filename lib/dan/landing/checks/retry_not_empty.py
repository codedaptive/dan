import errno
from collections.abc import Callable
from pathlib import Path

from dan.ports.landing import LandingPorts


def retry_not_empty(
    ports: LandingPorts, step: Callable[[Path], None], path: Path, *, tries: int = 3, pause: float = 0.2,
) -> None:
    for attempt in range(1, tries + 1):
        try:
            step(path)
            return
        except OSError as error:
            if error.errno != errno.ENOTEMPTY or attempt == tries:
                raise
        ports.clock.sleep(pause)
