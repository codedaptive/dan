import os
from collections.abc import Iterable
from pathlib import Path

from dan.buildq.slot.is_slot_wrapper import is_slot_wrapper
from dan.ports.files import Files


def real_tool_on_path(
    files: Files, name: str, path_text: str, skip: Iterable[Path] = ()
) -> str | None:
    skipped = set(skip)
    for directory in path_text.split(os.pathsep):
        if not directory or files.resolve(directory) in skipped:
            continue
        candidate = Path(directory) / name
        if files.executable(candidate) and not is_slot_wrapper(files, candidate):
            return str(candidate)
    return None
