from __future__ import annotations

import math
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.buildq.dependencies import Ports


def lock_take_time(ports: Ports, q: Path) -> float | None:
    try:
        taken = float(ports.files.read_text(q / ".runner.lock").strip())
    except (OSError, ValueError):
        return None
    return taken if math.isfinite(taken) else None
