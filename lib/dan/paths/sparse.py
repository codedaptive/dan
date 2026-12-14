"""Coverage of sparse request folders."""
from collections.abc import Callable, Iterable

from dan.paths.argv import argv_batches


def _covers(path: str, root: str, *, literal: bool) -> bool:
    folder = root if literal else root.rstrip("/")
    return root == "." or path == root or path.startswith(folder + "/")


def git_noise(path: str, sparse: tuple[str, ...], untracked: bool) -> bool:
    """Zone status uses literal sparse entries and ignores only untracked root cargo output."""
    if untracked and path.split("/", 1)[0] == "cargo-target":
        return True
    return not any(_covers(path, root, literal=True) for root in sparse)


def in_sparse(path: str, paths: Iterable[str]) -> bool:
    """Whether a repo path lies inside a folder's sparse paths ("." is the whole tree)."""
    return any(p == "" or _covers(path, p, literal=False) for p in paths)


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


def widen_for_run(paths: Iterable[str], *, sparse_paths: Callable[[], Iterable[str]],
                  widen: Callable[[tuple[str, ...]], object]) -> tuple[str, ...]:
    """Preserve sparse-list order and stop immediately on a refused batch."""
    before = set(sparse_paths())
    for batch in argv_batches(paths):
        widen(tuple(batch))
    return tuple(path for path in sparse_paths() if "." not in before and path not in before)
