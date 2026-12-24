from __future__ import annotations

from pathlib import Path

from dan.landing.checks.selection import zone_integration_tests
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def selected_nothing_cause(ports: LandingPorts, team: Team, folder: Path, zone: str) -> str | None:
    tests = zone_integration_tests(ports, team, zone, ports.tree_files(team, folder))
    if tests:
        return (f"holds integration test file {tests[0]} and selects no zone check; "
                "the zone needs a zone check for its tests")
    print(f"zit {zone}: no zone integration tests")
    return None
