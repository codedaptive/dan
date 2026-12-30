from __future__ import annotations

from pathlib import Path

from dan.landing.checks.selection import zone_integration_tests
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.testsel.defines_selected_test import defines_selected_test


def selected_nothing_cause(
    ports: LandingPorts, team: Team, folder: Path, zone: str, selector: str | None = None,
) -> str | None:
    """Why a zone that selected no test fails: its first integration test file, or with selector its first RIT file;
    None when it holds none."""
    tests = zone_integration_tests(ports, team, zone, ports.tree_files(team, folder))
    kind = "integration test"
    if selector is not None:
        kind = "RIT"
        tests = [f for f in tests
                 if defines_selected_test(ports.files.read_text(folder / f, errors="replace"), selector)]
    if not tests:
        return None
    return f"holds {kind} file {tests[0]} and selects no zone check; the zone needs a zone check for its tests"
