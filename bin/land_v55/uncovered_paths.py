from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def uncovered_paths(tree: str, paths: list[str], have: set[str]) -> list[str]:
    """Of paths, each stripped of surrounding whitespace and trailing "/" (as widen_folder compares them), in first
    place and once each: those the folder at tree does not already check out with the sparse paths have.
    A path is covered when in_sparse finds it in have ("." in have, the path itself, or a parent folder of it). Under
    ccwuji the folder is a git cone-mode sparse checkout, whose list names folders only and which always checks out
    the top-level files, so a path with no "/" that is a file in tree is covered too. jj's sparse list names files
    literally, so there a top-level file is covered only when listed."""
    cone = host.codeteam_jj.history() == "ccwuji"
    uncovered = []
    for path in (p.strip().rstrip("/") for p in paths):
        if path in uncovered or host.in_sparse(path, have):
            continue
        if cone and "/" not in path and (host.Path(tree) / path).is_file():
            continue
        uncovered.append(path)
    return uncovered
