# in_scope: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def in_scope(f: str, c: str) -> bool:
    """f is c, under the folder c, or matches the glob c, as the zone guard matches an owned path (lane_walls)."""
    return c in (".", "") or f == c or f.startswith(c + "/") or fnmatch.fnmatchcase(f, c)
