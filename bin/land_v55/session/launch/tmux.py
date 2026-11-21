from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def tmux(*a):
    return host.subprocess.run([host.TMUX, "-L", host.TMUX_SOCKET, *a], capture_output=True, text=True)
