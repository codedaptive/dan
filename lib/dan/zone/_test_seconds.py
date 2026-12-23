from pathlib import Path

from dan.zone._duration_rows import _duration_rows, _ranked_seconds


def _test_seconds(lines: list[str], root: Path) -> dict[str, float]:
    seconds: dict[str, float] = {}
    for path, suffix, elapsed in _duration_rows(lines, root):
        if suffix:
            node_id = path + suffix
            seconds[node_id] = seconds.get(node_id, 0.0) + elapsed
    return _ranked_seconds(seconds)
