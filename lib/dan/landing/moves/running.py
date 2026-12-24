from __future__ import annotations

from pathlib import Path

import dan.landing.moves.records as moves_records
from dan.landing.land_files import PUBLISHED_MARK
from dan.ports.landing import LandingPorts


def mark_running(ports: LandingPorts, path: Path, zone: str, ours: dict) -> None:
    """Save zone as "running" in the MOVES_FILE record at path, with PUBLISHED_MARK when its value in ours carries
    it, and set ours[zone] to that value; every other zone keeps its current value. A zone not in ours is left as it
    is."""
    if zone not in ours:
        return
    value = (PUBLISHED_MARK if ours[zone].startswith(PUBLISHED_MARK) else "") + "running"
    moves_records.save_moves_record(ports, path, {zone: value}, {})
    ours[zone] = value
