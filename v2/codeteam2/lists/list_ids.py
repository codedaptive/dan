"""The task list ids the team's launch scripts give its seats."""
from ..team.team import Team
from .seat_list_ids import seat_list_ids


def list_ids(team: Team) -> list[str]:
    """The seats' task list ids (seat_list_ids), sorted, no repeats; [] unless `[v2] status_lists` is the
    boolean true."""
    return sorted(set(seat_list_ids(team).values()))
