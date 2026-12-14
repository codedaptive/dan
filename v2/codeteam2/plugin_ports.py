"""Wire the plugin to the invoking terminal and its inherited herdr socket."""
import os
import sys
from pathlib import Path

from dan.plugin.add_team import add_team
from dan.ports.plugin import PluginPorts

from .cbreak import cbreak
from .machine import clock, files, open_panes, proc
from .wait_key import wait_key


def plugin_ports(command=None):
    # Only these two commands use the v1 team library, which adjusts the process search path.
    open_team = None
    if command in ("say", "questions"):
        from .program import open_team
    binary = files.expanduser(os.environ.get("HERDR_BIN_PATH") or "/opt/homebrew/bin/herdr")
    panes = open_panes("", plugin_bin=binary)
    return PluginPorts(files, clock, proc, panes, os.environ, Path.home(), Path.cwd(), sys.executable,
                       binary, open_team, print, input, sys.stdin.isatty, cbreak, wait_key)


def register(manifest, *, autostart):
    """Land's init runs outside herdr. Use the same configuration rules as the plugin."""
    return add_team(plugin_ports(), manifest, autostart=autostart)
