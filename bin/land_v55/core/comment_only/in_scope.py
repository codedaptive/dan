# in_scope: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
from dan.paths.patterns import path_matches


def in_scope(f: str, c: str) -> bool:
    """Scope c covers the whole repo ("." or "") or matches f by dan.paths.patterns.path_matches."""
    return c in (".", "") or path_matches(f, c)
