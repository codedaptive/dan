from .teams_here import teams_here

PLUGIN_ID = "codeteam.v2"


def cmd_open(ports, a):
    """An action that opens one of the plugin's popups."""
    if not teams_here(ports):
        return
    ports.proc.run([ports.herdr, "plugin", "pane", "open", "--plugin", PLUGIN_ID, "--entrypoint", a.rest[0]], capture="inherit", stdin=None)
