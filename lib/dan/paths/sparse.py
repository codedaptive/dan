"""Coverage of sparse request folders."""
from collections.abc import Iterable


def in_sparse(path: str, paths: Iterable[str]) -> bool:
    """Whether a repo path lies inside a folder's sparse paths ("." is the whole tree)."""
    return any(p in (".", "") or path == p or path.startswith(p.rstrip("/") + "/") for p in paths)


def normalized_paths(paths: Iterable[str]) -> list[str]:
    """Request paths in first-seen order, as compared by widen_folder."""
    return list(dict.fromkeys(path.strip().rstrip("/") for path in paths))


def uncovered_paths(paths: Iterable[str], have: set[str], recorded: set[str], root_files: set[str],
                    *, recorded_folders: bool) -> list[str]:
    """Normalized paths still needing a widen. Landing records exact paths, Wuji also records whole folders.

    A cone checks out all root files and descendants of sparse folders. Even there a new path must be
    recorded before a request can save an edit to it.
    """
    missing = []
    for path in paths:
        if "." in have or path in have:
            continue
        known = path in recorded or recorded_folders and any(path.startswith(p + "/") for p in recorded)
        if known and (in_sparse(path, have) or path in root_files):
            continue
        missing.append(path)
    return missing
