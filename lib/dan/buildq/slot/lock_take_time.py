from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from dan.model.lock_take_time import lock_take_time as parse_lock_take_time

if TYPE_CHECKING:
    from dan.buildq.dependencies import Ports


def lock_take_time(ports: Ports, q: Path) -> float | None:
    try:
        text = ports.files.read_text(q / ".runner.lock")
    except (OSError, ValueError):
        return None
    return parse_lock_take_time(text)
