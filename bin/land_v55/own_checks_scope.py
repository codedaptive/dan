from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def own_checks_scope(team: Team, zone: str) -> tuple[str, list[str]] | None:
    """Where a folder zone's own checks are (SPEC-tatertot-stage5 §1 "A folder zone's own checks", §2 G4): (the zone's
    path, the other zones' folders inside the repo to leave out, nested_zone_folders), or None for a zone named by
    ids. A lane with jin_checks is named by its ids whatever its path, and so is orc, which has no lane record: its ids
    are the manifest's orchestrator_jin_checks (§1 "The orc zone"). The zone's path is its lane's path; a glob zone
    (no lane record) takes its folder from team.zones, as guard_walls does. A zone at "." is a folder zone only when it
    has no lane record and every lane has its own folder (a glob, or a path other than "."): then the top jin.toml and
    those outside every zone's folder hold the root's checks. Any other zone at "." owns parts of the root by owns
    entries and has no folder of its own to walk."""
    lane = host.lane_rec(team, zone)
    if "jin_checks" in lane or zone == "orc":
        return None
    # A glob lane's record names no folder of its own; its zones take theirs from team.zones.
    lane = {} if "glob" in lane else lane
    path = (lane.get("path") or "").strip("/") or (
        "." if lane else next(iter(team.zones.get(zone) or []), "."))
    at_root = any((other.get("path") or "").strip("/") in ("", ".")
                  for other in team.m.get("lanes", []) if "glob" not in other)
    if path == "." and (lane or at_root):
        return None
    return path, host.nested_zone_folders(team, path)
