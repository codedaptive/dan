import subprocess

from .herdr_bin import herdr_bin
from .teams_here import teams_here


PLUGIN_ID = "codeteam.v2"


def cmd_open(a):
    """An action that opens one of the plugin's popups."""
    if not teams_here():
        return
    subprocess.run([herdr_bin(), "plugin", "pane", "open", "--plugin", PLUGIN_ID, "--entrypoint", a.rest[0]])
