"""The seconds each test file took in one zone-tool test run, read from the run's log."""
import re
from pathlib import Path

from dan.zone._duration_rows import DURATION_LINE as DURATION_LINE, _duration_rows, _ranked_seconds

DURATIONS_HEADER = re.compile(r"^=+ slowest (?:\d+ )?durations =+$")


def _file_seconds(lines: list[str], root: Path) -> dict[str, float]:
    seconds: dict[str, float] = {}
    for path, _, elapsed in _duration_rows(lines, root):
        seconds[path] = seconds.get(path, 0.0) + elapsed
    return _ranked_seconds(seconds)
