import os
from collections.abc import Iterable

from dan.landing.shared.commands import out
from dan.paths.patterns import path_matches
from dan.ports.landing import LandingPorts

# Commits own_base built by merging incomparable bases. Such a commit is not an ancestor of HEAD, so a three-dot diff
# from it would take one merge base again and re-enter the criss-cross; changed_files diffs it two-dot.


def changed_files(ports: LandingPorts, tree, base, head="HEAD"):
    span = [base, head] if base in ports.merged_bases else [f"{base}...{head}"]
    return [f for f in out(ports, tree, "diff", "--name-only", *span).splitlines() if f]


def touches_zone(zone_dirs: dict[str, list[str]], files: Iterable[str], zone: str) -> bool:
    """A file touches zone when one of the zone's dirs is the whole repo ("." or "") or matches the file by the walls'
    rule (dan.paths.patterns.path_matches)."""
    return any(in_scope(f, d) for f in files for d in zone_dirs.get(zone, []))


def in_zone(team, f, zone):
    """Test ownership, including overlapping whole-repo zones, rather than the first matching zone."""
    return touches_zone(team.zones, [f], zone)


def docs_only(files: list[str], suffixes: Iterable[str]) -> bool:
    return bool(files) and all(f.endswith(tuple(suffixes)) for f in files)


def zone_of_file(team, f):
    for z, dirs in team.zones.items():
        if any(d in (".", "") or f == d or f.startswith(d + "/") for d in dirs):
            return z
    return None


def declared_deps(team) -> dict:
    """{zone: [the zones it names]} for each lane that declares `deps`, a list of zone names (the key v5.5's
    lane_deps reads; an empty list counts). A list naming a zone that does not exist, or not a list of names, maps to
    None, as if nothing were declared."""
    out = {}
    for lane in team.m.get("lanes", []):
        if "glob" in lane or "deps" not in lane:
            continue
        name = lane.get("name") or os.path.basename(lane.get("path", ".").strip("/") or ".")
        deps = lane["deps"]
        ok = isinstance(deps, list) and all(isinstance(d, str) and d in team.zones for d in deps)
        out[name] = list(deps) if ok else None
    return out


def in_scope(f: str, c: str) -> bool:
    """Scope c covers the whole repo ("." or "") or matches f by dan.paths.patterns.path_matches."""
    return c in (".", "") or path_matches(f, c)
