from dan.ports.team import LandingTeam as Team


def lock_wait_deadline(team: Team) -> float:
    """Seconds before the team reports a lock wait without stopping it."""
    return team.c("lock_wait_deadline_s", 1800)
