from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.buildq.dependencies import Ports


def queue_dir(ports: Ports) -> Path:
    value = ports.env.get("CODETEAM_QUEUE_DIR")
    return ports.expand(value) if value else ports.root / "run" / "queue"
