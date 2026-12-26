from __future__ import annotations

from functools import partial
from pathlib import Path

import dan.landing.checks.owners as checks_owners
from dan.landing.checks.g7_builder import g7_builder
from dan.landing.checks.g7_no_step import g7_no_step
from dan.landing.checks.plan import INTEGRATION_COMMAND
from dan.landing.queue.followups import step_owner
from dan.landing.queue.plan import repo_integration_steps
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def zone_selection(
    ports: LandingPorts, team: Team, folder: Path, zone: str, paths: list[str]
) -> list[tuple[str, str]]:
    step_team, step_paths = checks_owners.code_read_view(team, paths)
    built = g7_builder(ports, step_team, folder)(
        [zone], step_paths, repo_integration_steps=partial(repo_integration_steps, ports=ports)
    )
    steps = [step for step in built if step_owner(step_team, step[0], ports=ports) == zone]
    if not steps:
        steps = g7_no_step(ports, step_team, folder, [zone], step_paths, [], lambda _zone: [])
    return [(name, INTEGRATION_COMMAND.format(command)) for name, command in steps]
