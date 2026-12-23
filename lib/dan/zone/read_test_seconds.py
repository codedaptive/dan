from pathlib import Path

from dan.zone.read_duration_rows import read_duration_rows
from dan.zone.record_ranked_seconds import record_ranked_seconds


def read_test_seconds(lines: list[str], root: Path) -> dict[str, float]:
    seconds: dict[str, float] = {}
    for path, suffix, elapsed in read_duration_rows(lines, root):
        if suffix:
            node_id = path + suffix
            seconds[node_id] = seconds.get(node_id, 0.0) + elapsed
    return record_ranked_seconds(seconds)
