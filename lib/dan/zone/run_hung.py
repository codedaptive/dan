import math
from pathlib import Path

from dan.zone.ports import ZoneContext
from dan.zone.run_beating import run_beating


def run_hung(q: Path, held: bool, age: float | None, stale: float, *, ports: ZoneContext) -> str | None:
    """Return why the runner is hung, using the lock take time when there is no beat, or None."""
    if not held or run_beating(held, age, stale):
        return None
    if age is not None:
        return f"last beat {int(age)} s ago"
    try:
        taken = float(ports.files.read_text(q / ".runner.lock").strip())
    except (OSError, ValueError):
        return None
    if not math.isfinite(taken):
        return None
    return "no beat" if ports.clock.now() - taken >= stale else None
