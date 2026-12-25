from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from dan.buildq.runner.read_queue_toml import read_queue_toml

if TYPE_CHECKING:
    from dan.buildq.dependencies import Ports


def queue_toml(ports: Ports, path: Path) -> dict:
    try:
        return read_queue_toml(ports, path)
    except (OSError, ValueError):
        return {}
