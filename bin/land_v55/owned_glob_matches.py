from __future__ import annotations

from fnmatch import fnmatchcase


def owned_glob_matches(owns: list[str], paths: list[str]) -> list[str]:
    """The paths that one of owns' wildcard entries (* ? [) matches, in paths' order, once each. A match is
    component by component: the same number of `/` parts, each part fnmatchcase'd, so `*` never crosses a `/`
    (`tests/x/test_*` matches `tests/x/test_a.py`, not `tests/x/sub/test_b.py`). Entries without a wildcard match
    nothing here. zit widens its folder with these, from the zone tip's file list, for the run: the zone's paths list
    a glob's matches in the main checkout and miss an owned file a joined request added on the zone's tip."""
    patterns = [entry.split("/") for entry in owns if any(ch in entry for ch in "*?[")]
    return list(dict.fromkeys(path for path in paths if _matches(path.split("/"), patterns)))


def _matches(parts: list[str], patterns: list[list[str]]) -> bool:
    return any(len(parts) == len(pattern) and all(map(fnmatchcase, parts, pattern)) for pattern in patterns)
