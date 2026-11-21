"""BUILDS body rows with no width."""
import math

from ._build_rows import _build_rows
from .render import Row


def _builds(builds: dict) -> list[Row]:
    """BUILDS body rows for running and queued jobs, runner, per-team counts, class limits, waits and warms (no
    width; the box lays them out against its body). Ignores malformed queue entries and never reads runner load
    fields."""
    return _build_rows(builds, math.inf)
