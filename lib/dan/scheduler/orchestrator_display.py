from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.team.team import Team


def orchestrator_display(team: Team) -> str:
    return team.ports.seats.launch_target(team.team_json(), "orc").display
