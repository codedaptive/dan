"""A team's task-list exception lines, read from its seats' lists."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from dan.model.team import TeamView
from dan.team.task_list_env import milestones_list_id
from .exceptions import exceptions
from .list_ids import list_ids
from .read_lists import read_lists

if TYPE_CHECKING:
    from dan.ports.files import Files


def exception_lines(team: TeamView, now: float, files: Files, root: Path) -> list[str]:
    """The exception lines of the lists the team's seats use (STEP-tasklists C.1), [] when none. `now` is
    epoch seconds; thresholds are [v2] lists_stale_h and lists_milestone_h, 4 hours each by default."""
    return exceptions(read_lists(list_ids(team), files, root), milestones_list_id(team.product), now,
                      float(team.cfg.get("lists_stale_h", 4)), float(team.cfg.get("lists_milestone_h", 4)))
