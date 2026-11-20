"""The teams the deck's left column draws a box for, the current team first."""


def left_team_order(teams: list[dict], current_team: dict | None) -> list[dict]:
    """A new list of the teams not "HALTED" that are "up" or have sessions, in the given order except that the team
    that is current_team (by identity, not equality) comes first. teams is not changed."""
    return sorted((t for t in teams if t.get("state") != "HALTED" and (t.get("state") == "up" or t.get("sessions"))),
                  key=lambda t: t is not current_team)
