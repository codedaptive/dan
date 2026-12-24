from __future__ import annotations

from pathlib import Path

import dan.landing.moves.records as moves_records
from dan.ports.landing import LandingPorts


def save_call_record(
    ports: LandingPorts, path: Path, kept: dict, ours: dict, previous: dict, waiting: set[str]
) -> dict:
    """Save the MOVES_FILE record at path after one move_zones call: kept, plus ours' value for each zone of waiting
    (the zones of the calls not yet run), so a moved zone leaves the record and a failed one reads its failure while
    the later calls run. Returns ours updated with the values this call saved."""
    record = kept | {zone: ours[zone] for zone in waiting if zone in ours}
    mine = dict(record)
    moves_records.save_moves_record(ports, path, record, previous, ours=ours)
    return ours | mine
