# in_scope: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
from lane_path_matches import path_matches


def in_scope(f: str, c: str) -> bool:
    """f is in scope c: c is the whole repo ("." or ""), or f matches c by the walls' rule (share/lane_path_matches)."""
    return c in (".", "") or path_matches(f, c)
