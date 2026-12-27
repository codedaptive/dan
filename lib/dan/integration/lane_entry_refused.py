"""lane_entry_refused: Stage 4's refusals of a v5.4 queue entry before anything is merged.

An entry without the fields queue_entry writes is set aside; one whose Stage 3 review is not "land" waits; one whose
members' branches moved past their queued tips is held (hold, lane_hold_moved), since merging the queued tips would
leave the later commits unlanded. Each refusal says why on stderr.
"""
from collections.abc import Callable
from pathlib import Path


def lane_entry_refused(p: Path, entry: dict, is_current: Callable[[dict], bool], set_aside: Callable[[Path], object],
                       hold: Callable[[Path, dict], bool], *, ports) -> bool:
    """Whether land_entry must refuse the entry read from p: set_aside(p) for a non-current entry, nothing for a
    review that is not "land", hold(p, entry)'s answer otherwise."""
    if not is_current(entry):
        set_aside(p)
        ports.error(f"{p.name}: a queue entry without current test and approval records; "
              f"run land again for {', '.join(map(str, entry.get('wos') or []))}")
        return True
    if entry["review"] != "land":
        ports.error(f"{entry['wo']}: its approval is not land")
        return True
    return hold(p, entry)
