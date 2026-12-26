from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.seat.director_includes import director_includes
from dan.seat.write_include_flag import write_include_flag


def approve_director_includes(files: Files, clock: Clock, root: Path, assistants: Mapping[str, Any],
                              cwd: Callable[[str], Path], config: Path) -> tuple[list[str], list[str], list[str]]:
    approved, withheld, lines = director_includes(files, root, assistants, cwd)
    if approved or withheld:
        lines += write_include_flag(files, clock, config, approved, withheld)
    return approved, withheld, lines
