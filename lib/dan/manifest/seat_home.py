from collections.abc import Callable, Mapping
from pathlib import Path

from dan.manifest.assistants_by_name import assistants_by_name
from dan.manifest.seat_display import seat_display


def seat_home(m: Mapping[str, object], root: Path, key: str, expand: Callable[[str], str | Path]) -> Path:
    if key == "orc":
        return root / "design" / seat_display(m, key, ())
    a = assistants_by_name(m).get(key)
    if a is not None:
        if a.get("external"):
            folder = a.get("home") or a.get("worktree")
            if not folder:
                raise ValueError(f"external seat {key!r} has neither home nor worktree")
            return Path(expand(folder))
        return root / (a.get("tier") or "design") / seat_display(m, key, ())
    return root / "workcrews" / key
