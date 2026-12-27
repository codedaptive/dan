"""In a Wuji request folder the designer may write SPEC* and INTERFACE* files.
The docs seat may write SPEC* only (SPEC v5.5 §26 steps 2 and 6).
"""
from pathlib import Path

from dan.hooks.words.glob_matches import glob_matches
from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.docs_seat import docs_seat
from dan.hooks.zone_guard.mentioned_docs import PROTECTED_PREFIXES as _PREFIXES
from dan.hooks.zone_guard.names_protected_doc import names_protected_doc
from dan.hooks.zone_guard.protected_doc_glob import protected_doc_glob
from dan.hooks.zone_guard.worktree_root import worktree_root
from dan.hooks.zone_guard.wuji_kind import wuji_kind


_WRITERS = ("the docs seat writes SPEC files from what landed; put nothing about it in your hand-back; "
            "there are no hand-written INTERFACE files")


def _contains_docs(ctx, folder: Path, prefixes: tuple[str, ...]) -> bool:
    for prefix in prefixes:
        matches = glob_matches(ctx, f"**/{protected_doc_glob(prefix)}", folder)
        if isinstance(matches, str) or any(
                names_protected_doc(Path(name).name, prefixes) and ctx.isfile(folder / name) for name in matches):
            return True
    return False


def docs_files_refusal(ctx, p: str, destructive: bool = False) -> str | None:
    """Refuse a protected request file or a destructive operation on a folder containing one."""
    path = Path(p)
    folder = destructive and ctx.isdir(path)
    prefixes = ("INTERFACE",) if docs_seat(ctx) else _PREFIXES
    if not folder and not names_protected_doc(path.name, prefixes):
        return None
    root = worktree_root(ctx, p)
    if root is None or (wuji_kind(ctx, root) or ("",))[0] != "request" or designer_seat(ctx):
        return None
    if not folder:
        return f"`{p}` is a protected request file: {_WRITERS}"
    if not _contains_docs(ctx, path, prefixes):
        return None
    return f"`{p}` holds protected request files (or more than the guard reads): {_WRITERS}"
