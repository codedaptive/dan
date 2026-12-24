from pathlib import PurePosixPath

from dan.layout.glob_match import glob_match
from dan.model.layout import Layout


def has_place(layout: Layout, entry: str) -> bool:
    path = PurePosixPath(entry)
    if not path.parts or path.parts[0] not in layout.top:
        return False
    return len(path.parts) == 1 or any(
        glob_match(root.path, str(candidate))
        for candidate in (path, *path.parents)
        for root in layout.roots
    )
