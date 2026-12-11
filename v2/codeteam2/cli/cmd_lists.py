import time

from ..lists.exception_lines import exception_lines
from ..lists.milestone_lines import milestone_lines


def cmd_lists(team, rt, a):
    """The team's task-list exception lines, then with --milestones its milestone summary (STEP-tasklists
    C.1, C.2); nothing to report prints nothing."""
    now = time.time()
    lines = exception_lines(team, now) + (milestone_lines(team, now) if a.milestones else [])
    for line in lines:
        print(line)
