from dan.ports.team_memory import TeamMemory
from dan.program.team_memory import central_memory
from dan.team.team import Team

from .lazy_team_memory import LazyTeamMemory
from .machine_toml import machine_toml


def central_team_memory(team: Team) -> TeamMemory:
    return LazyTeamMemory(lambda: central_memory(
        team.product, team.home, machine_toml(),
        repo_url=team.data.manifest.get("memory", {}).get("repo_url"),
    ))
