from pathlib import PurePosixPath

from dan.layout.glob_match import glob_match
from dan.layout.placement import Placement
from dan.model.layout import Layout


def _kinds(layout: Layout, folder: str) -> dict[str, tuple[str, ...]] | None:
    kinds: dict[str, tuple[str, ...]] | None = None
    for entry in layout.roots:
        if not glob_match("" if entry.path == "." else entry.path, folder):
            continue
        if kinds is None:
            kinds = {}
        for kind, patterns in entry.kinds.items():
            kinds[kind] = kinds.get(kind, ()) + patterns
    return kinds


def place(layout: Layout, path: str) -> Placement:
    file = PurePosixPath(path)
    root = None
    allowed: dict[str, tuple[str, ...]] = {}
    output = False
    inside = False
    for parent in file.parents:
        kinds = _kinds(layout, str(parent) if parent.parts else "")
        if kinds is None:
            continue
        relative = str(file.relative_to(parent))
        output = output or any(glob_match(p, relative) for p in kinds.get("output", ()))
        if root is None:
            root = str(parent)
            allowed = kinds
            inside = any(glob_match(p, relative) for patterns in kinds.values() for p in patterns)
    if file.parts[0] not in layout.top:
        return Placement(False, "top", None, {"top": layout.top}, output)
    if len(file.parts) == 1:
        return Placement(True, None, root, allowed, output)
    return Placement(inside, None if inside else "root", root, allowed, output)
