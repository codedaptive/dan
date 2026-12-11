"""The refusal of a write to a SPEC or INTERFACE file in a request folder (SPEC v5.5 §26 step 6): only the docs seat
(docs_seat) and the designer (designer_seat), and their subagents with the same environment, write them there. A
request folder is one whose Wuji record (wuji_kind) has kind "request", for any zone.
"""
from pathlib import Path

from zone_guard.designer_seat import designer_seat
from zone_guard.docs_seat import docs_seat
from zone_guard.worktree_root import worktree_root
from zone_guard.wuji_kind import wuji_kind


def docs_files_refusal(p) -> str | None:
    """The one-line refusal naming p and the docs seat when p (a resolved absolute path) has a basename starting with
    "SPEC" or "INTERFACE", the folder worktree_root gives for it is a request folder, and this session is neither the
    docs seat nor a designer; else None. The seats are read only for a matching path."""
    if not Path(p).name.startswith(("SPEC", "INTERFACE")):
        return None
    root = worktree_root(p)
    if root is None or (wuji_kind(root) or ("",))[0] != "request":
        return None
    if designer_seat() or docs_seat():
        return None
    return f"`{p}` is a SPEC or INTERFACE file in a request folder: the docs seat writes it after the squash publishes"
