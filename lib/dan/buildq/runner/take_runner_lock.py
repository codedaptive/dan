from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.buildq.dependencies import Ports


def take_runner_lock(ports: Ports, q: Path, wait: bool) -> int | None:
    deadline = ports.clock.monotonic() + 0.5
    while True:
        token = ports.files.lock(q / ".runner.lock", timeout=None if wait else 0)
        if token is not None:
            try:
                ports.files.write_locked(token, repr(ports.clock.now()) + "\n")
            except OSError:
                pass
            return token
        if ports.clock.monotonic() >= deadline:
            return None
        ports.clock.sleep(0.02)
