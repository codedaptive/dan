# touches_zone: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
from dan.paths.patterns import path_matches


def touches_zone(zone_dirs: dict[str, list[str]], files: Iterable[str], zone: str) -> bool:
    """A file touches zone when one of the zone's dirs is the whole repo ("." or "") or matches the file by the walls'
    rule (dan.paths.patterns.path_matches)."""
    return any(d in (".", "") or path_matches(f, d) for f in files for d in zone_dirs.get(zone, []))
