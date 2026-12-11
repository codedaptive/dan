"""A team's task-list exception lines, read from its seats' lists."""
from ..milestones_list_id import milestones_list_id
from ..team.team import Team
from .exceptions import exceptions
from .list_ids import list_ids
from .read_lists import read_lists


def exception_lines(team: Team, now: float) -> list[str]:
    """The exception lines of the lists the team's seats use (STEP-tasklists C.1), [] when none. `now` is
    epoch seconds; thresholds are [v2] lists_stale_h and lists_milestone_h, 4 hours each by default."""
    return exceptions(read_lists(list_ids(team)), milestones_list_id(team.product), now,
                      float(team.cfg.get("lists_stale_h", 4)), float(team.cfg.get("lists_milestone_h", 4)))
