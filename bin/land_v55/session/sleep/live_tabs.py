from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def live_tabs():
    """{tab name: tmux target} for every tab in the codeteam tmux server."""
    r = host.tmux("list-windows", "-a", "-F", "#{session_name}\t#{window_index}\t#{window_name}\t#{pane_dead}")
    tabs = {}
    for line in r.stdout.splitlines():
        sess, idx, name, dead = line.split("\t")
        if dead != "1":
            tabs[name] = f"={sess}:{idx}"
    return tabs
