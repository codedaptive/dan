"""The refusal of a write to a SPEC or INTERFACE file in a request folder (SPEC v5.5 §26 step 6): only the docs seat
(docs_seat) and the designer (designer_seat), and their subagents with the same environment, write them there. A
request folder is one whose Wuji record (wuji_kind) has kind "request", for any zone.
"""
from pathlib import Path

from glob_matches import glob_matches
from zone_guard.designer_seat import designer_seat
from zone_guard.docs_seat import docs_seat
from zone_guard.worktree_root import worktree_root
from zone_guard.wuji_kind import wuji_kind


_PREFIXES = ("SPEC", "INTERFACE")


def _contains_docs(folder: Path) -> bool:
    for prefix in _PREFIXES:
        matches = glob_matches(f"**/{prefix}*", folder)
        if isinstance(matches, str) or any((folder / name).is_file() for name in matches):
            return True
    return False


def docs_files_refusal(p: str, destructive: bool = False) -> str | None:
    """Refuse a request's docs file or a destructive operation on a folder containing one."""
    path = Path(p)
    folder = destructive and path.is_dir()
    if not folder and not path.name.startswith(_PREFIXES):
        return None
    root = worktree_root(p)
    if root is None or (wuji_kind(root) or ("",))[0] != "request":
        return None
    if designer_seat() or docs_seat():
        return None
    if not folder:
        return f"`{p}` is a SPEC or INTERFACE file in a request folder: the docs seat writes it after the squash publishes"
    if not _contains_docs(path):
        return None
    return (f"`{p}` holds a SPEC or INTERFACE file in a request folder (or more than the guard reads): "
            "the docs seat writes them after the squash publishes")
