from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ccjin_run_args(team: Team, zone: str, level: str) -> list[str]:
    """ccjin's arguments for the zone's checks at level (SPEC-tatertot-stage5 §1, §2 G4, G7), for G4 (level zone)
    and G7 (level integration). A lane whose manifest entry has jin_checks is named by its jin_checks.<level> ids,
    `run <id>...`, whatever its path, as zone-tool's ccjin_selector does. Otherwise the path form, `run --level
    <level> <path>`, is for a folder zone (a lane whose path is not ".") and for orc (no lane: path ".") on a team
    whose lanes all have their own paths, where the top jin.toml holds the root's checks; whether that path has a
    check at the level is ccjin_has_checks' answer. Any other zone sits at ".", where a path would select every
    zone's checks. With no ids (orc has no lane, so none) it is `run` alone: the zone has no check at the level, and
    no gate calls it, since ccjin would select every check."""
    lane = host.lane_rec(team, zone)
    path = lane.get("path") or "."
    if "jin_checks" not in lane and (
            path != "." or (not lane and all((other.get("path") or ".") != "." for other in team.m.get("lanes", [])))):
        return ["run", "--level", level, path]
    return ["run", *(lane.get("jin_checks", {}).get(level) or [])]
