from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def uncovered_paths(tree: str, paths: list[str], have: set[str], recorded: list[str]) -> list[str]:
    """Of paths, each stripped of surrounding whitespace and trailing "/" (as widen_folder compares them), in first
    place and once each: those a widen must still hand widen_folder for the folder at tree, whose sparse paths are
    have and whose land record holds recorded.
    A path is skipped when have holds "." or the path itself, as widen_folder skips it. A path recorded also holds is
    skipped too when the folder already checks it out: a parent folder of it is in have (in_sparse), or, under ccwuji,
    it has no "/" and is a file in tree, since a git cone-mode list names folders only and the cone always checks out
    the top-level files. A path recorded lacks is still handed on even then: ccwuji's need records it on the request,
    and save accepts an edit only to a path the request's record holds. jj's sparse list names files literally, so
    there a top-level file is checked out only when listed."""
    cone = host.codeteam_jj.history() == "ccwuji"
    known = {p.strip().rstrip("/") for p in recorded}
    uncovered = {}
    for path in (p.strip().rstrip("/") for p in paths):
        if path in uncovered or "." in have or path in have:
            continue
        if path in known and (host.in_sparse(path, have)
                              or cone and "/" not in path and (host.Path(tree) / path).is_file()):
            continue
        uncovered[path] = None
    return list(uncovered)
