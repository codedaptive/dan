"""The task list ids the team's launch scripts give its seats."""
from dan.model.team import TeamView


def list_ids(team: TeamView) -> list[str]:
    """The seats' task list ids (seat_list_ids), sorted, no repeats; [] unless `[v2] status_lists` is the
    boolean true."""
    return sorted(set(team.seat_lists.values())) if team.cfg.get("status_lists") is True else []
