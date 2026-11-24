"""A team row's task-list lines, shown in the deck's milestones panel: loop's `codeteam2 lists` exception and
milestone-summary lines, verbatim, when `[v2] status_lists` is the boolean true."""
from typing import Any

from ..team import Team


def team_task_lists(t2: Team, now: float) -> dict[str, Any]:
    """{"task_lists": {"exceptions", "summary"}} for the team row; {} when the switch is off (nothing imported or
    called) or both lists are empty, so the row gets no key; {"task_lists": "?"} when loop's functions cannot be
    imported or either raises."""
    if t2.cfg.get("status_lists") is not True:
        return {}
    # Imported here, not at the top: codeteam2.lists is loop's module, and the deck runs without it ("?").
    try:
        from ..lists.exception_lines import exception_lines
        from ..lists.milestone_lines import milestone_lines
        exceptions, summary = list(exception_lines(t2, now)), list(milestone_lines(t2, now))
    except Exception:     # loop's code can fail in any way; the row shows "?" and stays up
        return {"task_lists": "?"}
    if not exceptions and not summary:
        return {}
    return {"task_lists": {"exceptions": exceptions, "summary": summary}}
