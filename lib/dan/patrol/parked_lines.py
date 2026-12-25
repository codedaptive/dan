from collections.abc import Callable
from pathlib import Path

from dan.ports.clock import Clock
from dan.ports.files import Files

from .latest import latest
from .parked_list import parked_list
from .record import record


def parked_lines(files: Files, clock: Clock, team_dir: Path, records: list[dict], now: float,
                 covered: Callable[[dict], bool] | None = None) -> list[str]:
    stamp = team_dir / "parked.json"
    line = parked_list(records, latest(files, stamp)[0], now, covered=covered)
    if not line:
        return []
    record(files, clock, stamp, [line], now)
    return [line]
