"""A team's milestone summary lines, read from its seats' lists."""
from ..team.team import Team
from .list_ids import list_ids
from .read_lists import read_lists
from .summary import summary


def milestone_lines(team: Team, now: float) -> list[str]:
    """One line per milestone tag over the lists the team's seats use, sorted by tag number (STEP-tasklists
    C.2). `now` is epoch seconds; a task in progress counts as stalled past [v2] lists_stale_h (default 4)."""
    return summary(read_lists(list_ids(team)), now, float(team.cfg.get("lists_stale_h", 4)))
