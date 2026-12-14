from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.buildq.dependencies import Ports


def take_runner_lock(ports: Ports, q: Path, wait: bool) -> int | None:
    """Standby blocks. A normal start tolerates a client's brief liveness probe."""
    deadline = ports.clock.monotonic() + 0.5
    while True:
        token = ports.files.lock(q / ".runner.lock", timeout=None if wait else 0)
        if token is not None or ports.clock.monotonic() >= deadline:
            return token
        ports.clock.sleep(0.02)
