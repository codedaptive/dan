from __future__ import annotations

import os
from pathlib import Path

import dan.landing.checks.inventory as checks_inventory
from dan.landing.landing.roots import lane_rec
from dan.landing.reach.paths import in_scope
from dan.paths.testfile_rules import is_test_file
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def ccjin_run_args(team: Team, zone: str, level: str) -> list[str]:
    """ccjin's arguments for a zone named by ids (own_checks_scope None; SPEC-tatertot-stage5 §1, §2 G4), for G4
    (level zone): `run <id>...` with the lane's jin_checks.<level> ids, as zone-tool's ccjin_selector does, or for orc,
    which has no lane, the manifest's orchestrator_jin_checks.<level> ids (§1 "The orc zone"). With no ids it is `run`
    alone: the zone selects no check at the level, and ccjin_zit runs no ccjin on it, since ccjin would select every
    check."""
    return ["run", *(named_checks(team, zone).get(level) or [])]


def named_checks(team: Team, zone: str) -> dict[str, list[str]]:
    """The explicit check ids by level, including the orchestrator's root lane."""
    return team.m.get("orchestrator_jin_checks", {}) if zone == "orc" else lane_rec(team, zone).get("jin_checks", {})


def own_checks_scope(ports: LandingPorts, team: Team, zone: str) -> tuple[str, list[str]] | None:
    """Where a folder zone's own checks are (SPEC-tatertot-stage5 §1 "A folder zone's own checks", §2 G4): (the zone's
    path, the other zones' folders inside the repo to leave out, nested_zone_folders), or None for a zone named by
    ids. A lane with jin_checks is named by its ids whatever its path, and so is orc, which has no lane record: its ids
    are the manifest's orchestrator_jin_checks (§1 "The orc zone"). The zone's path is its lane's path; a glob zone
    (no lane record) takes its folder from team.zones, as guard_walls does. A zone at "." is a folder zone only when it
    has no lane record and every lane has its own folder (a glob, or a path other than "."): then the top jin.toml and
    those outside every zone's folder hold the root's checks. Any other zone at "." owns parts of the root by owns
    entries and has no folder of its own to walk."""
    lane = lane_rec(team, zone)
    if "jin_checks" in lane or zone == "orc":
        return None
    # A glob lane's record names no folder of its own; its zones take theirs from team.zones.
    lane = {} if "glob" in lane else lane
    path = (lane.get("path") or "").strip("/") or ("." if lane else next(iter(team.zones.get(zone) or []), "."))
    at_root = any(
        (other.get("path") or "").strip("/") in ("", ".") for other in team.m.get("lanes", []) if "glob" not in other
    )
    if path == "." and (lane or at_root):
        return None
    return path, nested_zone_folders(ports, team, path)


def nested_zone_folders(ports: LandingPorts, team: Team, path: str) -> list[str]:
    """The other zones' folders a folder zone at path leaves out, sorted: every lane's path other than "." and every
    folder (relative to team.repo) a glob lane's glob matches, less path itself. A folder outside path is listed too;
    it holds nothing under path, so leaving it out changes nothing."""
    lanes = team.m.get("lanes", [])
    paths = {(lane.get("path") or "").strip("/") or "." for lane in lanes if "glob" not in lane}
    globbed = {
        os.path.relpath(p, team.repo)
        for lane in lanes
        if "glob" in lane
        for p in ports.files.glob(str(team.repo / lane["glob"]))
        if ports.files.is_dir(p)
    }
    return sorted((paths | globbed) - {".", path})


def zone_test_files(ports: LandingPorts, team: Team, zone: str, files: list[str]) -> list[str]:
    """The zone's own test files among files (a revision's paths), sorted (SPEC-tatertot-stage5 §2 G4, "Holds an
    integration test file", which zone_integration_tests narrows these to): those is_test_file
    reads as test files with the team's [land] test_globs, by path only. A folder zone
    (own_checks_scope gives its path and nested folders) owns the files under its path ("." is every file) and not
    under a nested zone's folder; a zone named by ids owns the files one of its owns entries matches (in_scope):
    team.zones' entries, or for orc, which the manifest names no lane for, its top-level orchestrator_owns."""
    scope = own_checks_scope(ports, team, zone)
    if scope is None:
        owns = team.m.get("orchestrator_owns", []) if zone == "orc" else team.zones[zone]
        own = [f for f in files if any(in_scope(f, entry) for entry in owns)]
    else:
        path, nested = scope
        own = [f for f in files if in_scope(f, path) and not any(in_scope(f, n) for n in nested)]
    globs = team.c("test_globs", [])
    return sorted(f for f in own if is_test_file(f, globs))


def zone_integration_tests(ports: LandingPorts, team: Team, zone: str, files: list[str]) -> list[str]:
    """The zone's integration test files among files (a revision's paths), sorted: its test files (zone_test_files)
    with a parent folder named `integration` in any case (SPEC v5.5 §6 step 2; SPEC-tatertot-stage5 §2 G4). G4 for a
    zone that selects no zone check, or selected nothing, counts only these: a unit or validation test file does not
    make the zone need a zone check."""
    return [
        f
        for f in zone_test_files(ports, team, zone, files)
        if any(part.lower() == "integration" for part in f.split("/")[:-1])
    ]


def tree_files(ports: LandingPorts, team: Team, tree: Path) -> list[str]:
    """The paths the tested tree's revision (@) holds."""
    return ports.history.file_list(tree, "@")


def zone_check_ids(ports: LandingPorts, team: Team, tree: Path, zone: str, level: str) -> list[str]:
    """The ccjin check ids of zone at level (SPEC-tatertot-stage5 §2 G1, G4): the lane's jin_checks (orc's
    orchestrator_jin_checks) for a zone named by ids, else a folder zone's own checks in the jin.toml files at or
    under its path in tree (own_check_ids, which raises ValueError for a check file it cannot read)."""
    scope = own_checks_scope(ports, team, zone)
    if scope is None:
        return ccjin_run_args(team, zone, level)[1:]
    return checks_inventory.own_check_ids(ports, Path(tree), *scope, level)
