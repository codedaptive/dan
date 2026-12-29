from dataclasses import dataclass

from dan.model.dirty_folder import DirtyFolder


@dataclass(frozen=True)
class DirtyScan:
    rows: tuple[DirtyFolder, ...]
    unreadable: tuple[str, ...]
    unreadable_zones: tuple[tuple[str, str | None], ...] = ()
    unjoined: tuple[DirtyFolder, ...] = ()
