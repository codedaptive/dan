from __future__ import annotations

from fnmatch import fnmatchcase


def owned_glob_matches(owns: list[str], paths: list[str]) -> list[str]:
    """The paths that one of owns' wildcard entries (* ? [) matches, in paths' order, once each. A match is
    component by component: the same number of `/` parts, each part fnmatchcase'd, so `*` never crosses a `/`
    (`tests/x/test_*` matches `tests/x/test_a.py`, not `tests/x/sub/test_b.py`), and a part starting with "." only
    by a pattern part starting with ".", as glob.glob matches dot names. Entries without a wildcard match
    nothing here. zone_folder_paths expands a folder's globs with it over a commit's file list (and its folders), zit
    widens its folder for the run with the zone tip's files that its owns match, and covered_files matches a ccjin
    check's glob covers with it."""
    patterns = [entry.split("/") for entry in owns if any(ch in entry for ch in "*?[")]
    return list(dict.fromkeys(path for path in paths if _matches(path.split("/"), patterns)))


def _matches(parts: list[str], patterns: list[list[str]]) -> bool:
    return any(len(parts) == len(pattern) and all(map(_part_matches, parts, pattern)) for pattern in patterns)


def _part_matches(part: str, pattern: str) -> bool:
    return part.startswith(".") == pattern.startswith(".") and fnmatchcase(part, pattern)
