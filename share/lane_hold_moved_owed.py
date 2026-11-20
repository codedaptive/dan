"""lane_hold_moved_owed: hold each ready owed queue entry whose branches moved, before queue-run picks a batch.

An entry that owes Stage 2's integration step lands in a batch; a moved one refused inside the batch would stop the
rest of it. Holding it before ready_batch keeps it out of the batch, so the rest lands. An entry that lands alone
meets the same check in land_entry. An entry missing the fields queue_entry writes is left alone here, so land_entry
sets it aside as before.
"""
from collections.abc import Callable
from pathlib import Path


def lane_hold_moved_owed(queued: dict[Path, dict], is_current: Callable[[dict], bool],
                         hold: Callable[[Path, dict], bool]) -> None:
    """hold(p, entry) for each entry in queued that is current, not held, reviewed "land" and owes the integration
    step; hold sets entry["hold"] on the dict it is given, so the caller's queued shows it."""
    for p, entry in queued.items():
        if is_current(entry) and not entry.get("hold") and entry.get("review") == "land" \
                and entry.get("integration") == "owed":
            hold(p, entry)
