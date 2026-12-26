from pathlib import Path

from dan.paths.runner_beat_age import runner_beat_age


def beat_age_seconds(ports, q: Path) -> float:
    age = runner_beat_age(q, ports=ports)
    return float("inf") if age is None else age
