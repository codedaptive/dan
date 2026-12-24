from collections.abc import Callable
from pathlib import Path


def lane_entry_refused(p: Path, entry: dict, is_current: Callable[[dict], bool], set_aside: Callable[[Path], object],
                       hold: Callable[[Path, dict], bool], *, ports) -> bool:
    if not is_current(entry):
        set_aside(p)
        ports.error(f"{p.name}: a queue entry without current Stage 2/3 records; "
              f"run land again for {', '.join(map(str, entry.get('wos') or []))}")
        return True
    if entry["review"] != "land":
        ports.error(f"{entry['wo']}: its approval review is not land")
        return True
    return hold(p, entry)
