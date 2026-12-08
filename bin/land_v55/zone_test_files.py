from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_test_files(team: Team, zone: str, files: list[str]) -> list[str]:
    """The zone's own test files among files (a revision's paths), sorted (SPEC-tatertot-stage5 §2 G4, "Holds an
    integration test file", which zone_integration_tests narrows these to): those is_test_file
    reads as test files with the team's [land] test_globs, by path only. A folder zone
    (own_checks_scope gives its path and nested folders) owns the files under its path ("." is every file) and not
    under a nested zone's folder; a zone named by ids owns the files one of its owns entries matches (in_scope):
    team.zones' entries, or for orc, which the manifest names no lane for, its top-level orchestrator_owns."""
    scope = host.own_checks_scope(team, zone)
    if scope is None:
        owns = team.m.get("orchestrator_owns", []) if zone == "orc" else team.zones[zone]
        own = [f for f in files if any(host.in_scope(f, entry) for entry in owns)]
    else:
        path, nested = scope
        own = [f for f in files if host.in_scope(f, path) and not any(host.in_scope(f, n) for n in nested)]
    globs = team.c("test_globs", [])
    return sorted(f for f in own if host.is_test_file(f, globs))
