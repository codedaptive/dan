from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def live_tabs():
    """{tab name: tmux target} for every tab in the codeteam tmux server; {} when that server is not there (tmux says
    "no server running", or "error connecting to" its socket with "No such file or directory" or, for a stale
    socket, "Connection refused"). Any other tmux failure raises RuntimeError with its exit code and stderr. Lines
    are split on newline (LF) only, since a window name may hold other line separators (U+2028, U+0085); a line
    that is not four tab-separated fields raises RuntimeError with that line."""
    r = host.tmux("list-windows", "-a", "-F", "#{session_name}\t#{window_index}\t#{window_name}\t#{pane_dead}")
    if r.returncode != 0:
        # No codeteam tmux server is a normal state: type_into then falls back to Terminal.
        if "no server running" in r.stderr or ("error connecting to" in r.stderr and (
                "No such file or directory" in r.stderr or "Connection refused" in r.stderr)):
            return {}
        raise RuntimeError(f"tmux list-windows -a: exit {r.returncode}, stderr {r.stderr.strip()!r}")
    tabs = {}
    for line in r.stdout.removesuffix("\n").split("\n") if r.stdout else []:
        # tmux refuses a tab or newline in a name, so a line that is not four fields is a bad read: fail closed with the raw line.
        fields = line.split("\t")
        if len(fields) != 4:
            raise RuntimeError(f"tmux list-windows -a: unparseable line {line!r}")
        sess, idx, name, dead = fields
        if dead != "1":
            tabs[name] = f"={sess}:{idx}"
    return tabs
