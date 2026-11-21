import subprocess
import sys

from .. import plugin as _pkg
from .constants import CODETEAM2


def cmd_wake(a):
    """Start launch for the focused session in its own process and return at once.

    launch can wait a long time behind other sessions' starts; wake-run waits on it and posts the
    notice when it is done.
    """
    # focused_team, focused_agent and notify are looked up on the package: integration/test_wake_run_launch.py
    # patches them on codeteam2.plugin.
    mf, agent = _pkg.focused_team(), _pkg.focused_agent()
    if not mf or not agent:
        _pkg.notify("codeteam", "launch: focus a codeteam session's pane first")
        return
    subprocess.Popen([sys.executable, str(CODETEAM2), "plugin", "wake-run", mf, agent], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _pkg.notify("codeteam wake", f"launching {agent}; a notice follows when launch is done")
