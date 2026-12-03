from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def own_checks_scope(team: Team, zone: str) -> tuple[str, list[str]] | None:
    """Where a folder zone's own checks are (SPEC-tatertot-stage5 §1 "A folder zone's own checks", §2 G4): (the zone's
    path, the other zones' folders inside the repo to leave out), or None for a zone named by ids. A lane with
    jin_checks is named by its ids whatever its path. The zone's path is its lane's path; a glob zone (no lane record)
    takes its folder from team.zones, as guard_walls does; a zone the manifest does not name (orc) is at ".". A zone
    at "." is a folder zone only when it has no lane record and every lane has its own folder (a glob, or a path other
    than "."): then the top jin.toml and those outside every zone's folder hold the root's checks. Any other zone at
    "." owns parts of the root by owns entries and has no folder of its own to walk. The folders left out are every
    lane's path other than "." and every folder a glob lane's glob matches, less the zone's own path."""
    lane = host.lane_rec(team, zone)
    if "jin_checks" in lane:
        return None
    # A glob lane's record names no folder of its own; its zones take theirs from team.zones.
    lane = {} if "glob" in lane else lane
    lanes = team.m.get("lanes", [])
    paths = {(other.get("path") or "").strip("/") or "." for other in lanes if "glob" not in other}
    path = (lane.get("path") or "").strip("/") or (
        "." if lane else next(iter(team.zones.get(zone) or []), "."))
    if path == "." and (lane or "." in paths):
        return None
    globbed = {host.os.path.relpath(p, team.repo) for other in lanes if "glob" in other
               for p in host.glob.glob(str(team.repo / other["glob"])) if host.os.path.isdir(p)}
    return path, sorted((paths | globbed) - {".", path})
