"""The seconds each test file took in one zone-tool test run, read from the run's log."""
from pathlib import Path

from dan.zone.read_duration_rows import read_duration_rows
from dan.zone.record_ranked_seconds import record_ranked_seconds


def _file_seconds(lines: list[str], root: Path) -> dict[str, float]:
    seconds: dict[str, float] = {}
    for path, _, elapsed in read_duration_rows(lines, root):
        seconds[path] = seconds.get(path, 0.0) + elapsed
    return record_ranked_seconds(seconds)
