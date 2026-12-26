from __future__ import annotations

from functools import partial
from pathlib import Path

import dan.landing.checks.owners as checks_owners
from dan.landing.checks.g7_builder import g7_builder
from dan.landing.checks.g7_step_commands import g7_step_commands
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
    return g7_step_commands(ports, step_team, folder, [zone], step_paths, steps, lambda _zone: [])
