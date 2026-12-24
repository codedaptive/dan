from dan.ports.team_memory import TeamMemory
from dan.team.team import Team


def scoped_memory(team: Team, scope: str) -> TeamMemory:
    return team.memory if scope == "repo" else team.central_memory
