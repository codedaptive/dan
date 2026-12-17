from __future__ import annotations

import os
from pathlib import Path

from dan.landing.landing.roots import lane_rec
from dan.landing.reach.paths import in_scope
from dan.paths.testfile_rules import is_test_file
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def own_checks_scope(ports: LandingPorts, team: Team, zone: str) -> tuple[str, list[str]] | None:
    lane = lane_rec(team, zone)
    if lane.get("owns") or zone == "orc":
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
