"""parked_lines: report the held work orders once a day."""
from pathlib import Path

from dan.ports.clock import Clock
from dan.ports.files import Files

from .latest import latest
from .parked_list import parked_list
from .record import record


def parked_lines(files: Files, clock: Clock, team_dir: Path, records: list[dict], now: float) -> list[str]:
    """The line to report now, if any; a reported line is stamped in parked.json."""
    stamp = team_dir / "parked.json"
    line = parked_list(records, latest(files, stamp)[0], now)
    if not line:
        return []
    record(files, clock, stamp, [line], now)
    return [line]
