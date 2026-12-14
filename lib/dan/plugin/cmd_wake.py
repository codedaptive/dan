from dan.team.constants import CODETEAM2

from .focused_agent import focused_agent
from .focused_team import focused_team


def cmd_wake(ports, a):
    """Start launch for the focused session in its own process and return at once.

    launch can wait a long time behind other sessions' starts; wake-run waits on it and posts the
    notice when it is done.
    """
    mf, agent = focused_team(ports), focused_agent(ports)
    if not mf or not agent:
        ports.panes.notify("codeteam", "launch: focus a codeteam session's pane first")
        return
    ports.proc.spawn_detached([ports.python, str(CODETEAM2), "plugin", "wake-run", mf, agent])
    ports.panes.notify("codeteam wake", f"launching {agent}; a notice follows when launch is done")
