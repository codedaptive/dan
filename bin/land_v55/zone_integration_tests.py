from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_integration_tests(team: Team, zone: str, files: list[str]) -> list[str]:
    """The zone's integration test files among files (a revision's paths), sorted: its test files (zone_test_files)
    with a parent folder named `integration` in any case (SPEC v5.5 §6 step 2; SPEC-tatertot-stage5 §2 G4). G4 for a
    zone that selects no zone check, or selected nothing, counts only these: a unit or validation test file does not
    make the zone need a zone check."""
    return [f for f in host.zone_test_files(team, zone, files)
            if any(part.lower() == "integration" for part in f.split("/")[:-1])]
