from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from dan.landing.checks.g7_no_step import g7_no_step
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

INTEGRATION_COMMAND = "( export GROUP=integration CODETEAM_TEST_GROUP=integration; {}\n)"


def g7_step_commands(
    ports: LandingPorts, team: Team, folder: Path, zones: list[str], paths: list[str], steps: list[tuple[str, str]],
    steps_alone: Callable[[str], list[tuple[str, str]]], before: Iterable[tuple[str, str]] = (),
) -> list[tuple[str, str]]:
    stepless = g7_no_step(ports, team, folder, zones, paths, steps, steps_alone)
    return [(name, INTEGRATION_COMMAND.format(command)) for name, command in (*before, *steps, *stepless)]
