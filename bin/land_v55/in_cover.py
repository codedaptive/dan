from __future__ import annotations

from fnmatch import fnmatchcase


def in_cover(covers: list[str], paths: list[str]) -> bool:
    """Whether a check's covers take in one of paths by ccjin's covers rule (SPEC v5.5 §8 step 3, "On a team that
    tests through ccjin", rule 3): covers [] is the whole repository, so True; otherwise a cover takes in a path when
    its "/"-separated parts match the path's leading parts one by one, each with a case-sensitive fnmatch, and the
    cover has no more parts than the path (`src` covers src/deep/d.py, `*.py` covers top.py but not src/a.py). One
    trailing "/" of a cover is stripped."""
    return not covers or any(_covers(cover, path) for cover in covers for path in paths)


def _covers(cover: str, path: str) -> bool:
    parts, path_parts = cover.removesuffix("/").split("/"), path.split("/")
    return len(parts) <= len(path_parts) and all(map(fnmatchcase, path_parts, parts))
