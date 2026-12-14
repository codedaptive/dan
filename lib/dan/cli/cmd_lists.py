from dan.lists.reports import exception_lines, milestone_lines


def cmd_lists(ports, team, rt, a):
    """The team's task-list exception lines, then with --milestones its milestone summary (STEP-tasklists
    C.1, C.2); nothing to report prints nothing."""
    now = team.ports.clock.now()
    lines = exception_lines(team, now) + (milestone_lines(team, now) if a.milestones else [])
    for line in lines:
        ports.out(line)
