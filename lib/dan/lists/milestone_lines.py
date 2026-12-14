"""A team's milestone summary lines, read from its seats' lists."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from dan.model.team import TeamView
from .list_ids import list_ids
from .read_lists import read_lists
from .summary import summary

if TYPE_CHECKING:
    from dan.ports.files import Files


def milestone_lines(team: TeamView, now: float, files: Files, root: Path) -> list[str]:
    """One line per milestone tag over the lists the team's seats use, sorted by tag number (STEP-tasklists
    C.2). `now` is epoch seconds; a task in progress counts as stalled past [v2] lists_stale_h (default 4)."""
    return summary(read_lists(list_ids(team), files, root), now, float(team.cfg.get("lists_stale_h", 4)))
