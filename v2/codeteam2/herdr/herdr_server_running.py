"""Herdr.server_running: whether this session's herdr server answers, bound in Herdr's class body (herdr/herdr.py)."""
import subprocess

from .constants import HERDR_BIN


def server_running(self):
    r = subprocess.run([HERDR_BIN, "status", "server"], capture_output=True, text=True,
                       env=self._env(), timeout=15)
    return "status: running" in r.stdout
