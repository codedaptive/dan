from pathlib import Path

from dan.model.lock_take_time import lock_take_time
from dan.zone.ports import ZoneContext
from dan.zone.run_beating import run_beating


def run_hung(q: Path, held: bool, age: float | None, stale: float, *, ports: ZoneContext) -> str | None:
    """Return why the runner is hung, using the lock take time when there is no beat, or None."""
    if not held or run_beating(held, age, stale):
        return None
    if age is not None:
        return f"last beat {int(age)} s ago"
    try:
        taken = lock_take_time(ports.files.read_text(q / ".runner.lock"))
    except (OSError, ValueError):
        return None
    if taken is None:
        return None
    return "no beat" if ports.clock.now() - taken >= stale else None
