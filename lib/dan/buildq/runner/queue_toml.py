from __future__ import annotations

import tomllib
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.buildq.dependencies import Ports


def queue_toml(ports: Ports, path: Path) -> dict:
    try:
        return tomllib.loads(ports.files.read_text(path))
    except (OSError, ValueError):
        return {}
