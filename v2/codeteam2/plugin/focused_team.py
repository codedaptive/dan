from .focused_workspace_label import focused_workspace_label
from .teams_here import teams_here


def focused_team():
    """The team of the focused workspace; the only team here if there is just one."""
    teams = teams_here()
    label = focused_workspace_label()
    for mf, product, _ in teams:
        if product == label:
            return mf
    return teams[0][0] if len(teams) == 1 else None
