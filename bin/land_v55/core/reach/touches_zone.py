# touches_zone: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def touches_zone(zone_dirs: dict[str, list[str]], files: Iterable[str], zone: str) -> bool:
    """The rule of share/lane_walls.py: a zone dir owns itself, what is under it, and what it matches as a
    case-sensitive glob (`*` crosses `/`, as fnmatch's does)."""
    return any(d in (".", "") or f == d or f.startswith(d + "/") or fnmatch.fnmatchcase(f, d)
               for f in files for d in zone_dirs.get(zone, []))
