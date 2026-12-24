from dataclasses import dataclass

from dan.model.dirty_folder import DirtyFolder


@dataclass(frozen=True)
class DirtyScan:
    rows: tuple[DirtyFolder, ...]
    unreadable: tuple[str, ...]
