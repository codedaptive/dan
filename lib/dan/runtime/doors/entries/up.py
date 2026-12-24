from pathlib import Path

from dan.runtime.doors.entries.loop import loop


def up(root: Path, argv: list[str]) -> int | None:
    return loop(root, ["up", *argv])
