"""uncovered_paths: the paths a request folder's widen must still hand `ccwuji need`, for codeteam_jj.uncovered_paths."""

from pathlib import Path


def uncovered_paths(tree, paths, have, recorded) -> list[str]:
    """Of paths, each stripped of surrounding whitespace and trailing "/", in first place and once each: those a widen
    must still hand `ccwuji need` for the folder at tree, whose sparse paths are have and whose request record holds
    recorded.
    A path is skipped when have holds "." or the path itself. A path recorded holds, or that lies under a folder recorded
    holds, is skipped too when the folder already checks it out: a parent folder of it is in have, or it has no "/" and
    is a file in tree, since ccwuji's git cone-mode list names folders only and the cone always checks out the top-level
    files. A path recorded lacks is still handed on even then: `ccwuji need` records it on the request, and save accepts
    an edit only to a path the request's record holds."""
    known = {p.strip().rstrip("/") for p in recorded}
    uncovered = {}
    for path in (p.strip().rstrip("/") for p in paths):
        if path in uncovered or "." in have or path in have:
            continue
        if _is_recorded(path, known) and (_in_sparse(path, have) or "/" not in path and (Path(tree) / path).is_file()):
            continue
        uncovered[path] = None
    return list(uncovered)


def _is_recorded(path, known) -> bool:
    """Whether a repo path is in a request's record: named there, or under a folder named there (a cut records a
    folder in place of its files)."""
    return any(path == entry or path.startswith(entry + "/") for entry in known)


def _in_sparse(path, paths) -> bool:
    """Whether a repo path lies inside a folder's sparse paths ("." is the whole tree)."""
    return any(p in (".", "") or path == p or path.startswith(p.rstrip("/") + "/") for p in paths)
