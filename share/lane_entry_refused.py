"""lane_entry_refused: Stage 4's refusals of a v5.4 queue entry before anything is merged.

An entry without the fields queue_entry writes is set aside; one whose Stage 3 review is not "land" waits; one whose
members' branches moved past their queued tips is held (hold, lane_hold_moved), since merging the queued tips and
deleting the branches would lose the later commits. Each refusal says why on stderr.
"""
import sys
from collections.abc import Callable
from pathlib import Path


def lane_entry_refused(p: Path, entry: dict, is_current: Callable[[dict], bool], set_aside: Callable[[Path], object],
                       hold: Callable[[Path, dict], bool]) -> bool:
    """Whether land_entry must refuse the entry read from p: set_aside(p) for a non-current entry, nothing for a
    review that is not "land", hold(p, entry)'s answer otherwise."""
    if not is_current(entry):
        set_aside(p)
        print(f"{p.name}: a queue entry without current Stage 2/3 records; "
              f"run land again for {', '.join(map(str, entry.get('wos') or []))}", file=sys.stderr)
        return True
    if entry["review"] != "land":
        print(f"{entry['wo']}: Stage 3 review is not land", file=sys.stderr)
        return True
    return hold(p, entry)
