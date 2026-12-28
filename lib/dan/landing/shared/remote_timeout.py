from dan.ports.team import LandingTeam as Team


def remote_timeout(team: Team) -> float:
    return team.c("git_remote_timeout_seconds", 120)
