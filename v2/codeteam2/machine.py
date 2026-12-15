"""Host resources shared by the standalone plugin and the session runtime."""
import os
from pathlib import Path

from dan.program.local_git import LocalGit


class Machine(LocalGit):
    env = os.environ


machine = Machine()


def open_panes(session, *, plugin_bin=None):
    """Use the same foreground process reader for the loop and the continue sweep."""
    from dan.adapters.panes import TerminalPanes

    from codeteam2.herdr.constants import HERDR_BIN

    return TerminalPanes(machine.proc, machine.files, machine.clock, session, herdr=plugin_bin or HERDR_BIN, tmux="tmux",
                         plugin=plugin_bin is not None,
                         socket="codeteam", env=os.environ, use_terminal=False,
                         directory=Path.home() / ".local/state/codeteam2/launchd",
                         launchd=machine.launchd)
