from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def owned_pane(t, team, n, e) -> str | None:
    """The tmux pane id (e.g. "%3") of session n's tab when the recorded claude owns it, else None. Owned: the
    session takes keys (not typed_off), its tab is a live window in the codeteam tmux server, the recorded pid is
    alive with its recorded start time (owner_matches), and the pane's process is e["pid"] or shares its process
    group. The pane id and pane pid come from one display-message call, so the pane checked is the pane typed into.
    A Terminal-only tab is never owned. A probe that fails (tmux list-windows or display-message, or ps for a live
    pid) raises RuntimeError naming the command and what it returned: a failed probe is not a "not owned"."""
    if host.typed_off(t, n):
        return None
    tabs = host.live_tabs()
    tab = host.tab_of(t, team, n)
    if tab not in tabs or not host._rt().owner_matches(e):
        return None
    r = host.tmux("display-message", "-p", "-t", tabs[tab], "#{pane_id} #{pane_pid}")
    fields = r.stdout.split()
    if r.returncode != 0 or len(fields) != 2 or not fields[1].isdigit():
        raise RuntimeError(f"tmux display-message -t {tabs[tab]}: exit {r.returncode}, stdout {r.stdout.strip()!r}, "
                           f"stderr {r.stderr.strip()!r}")
    pane, pane_pid = fields[0], int(fields[1])
    pid = int(e["pid"])
    if pane_pid == pid:
        return pane
    group = _pgid(pid)
    return pane if group is not None and group == _pgid(pane_pid) else None


def _pgid(pid: int) -> int | None:
    """The process group id of pid, or None when the process is gone. A ps failure for a live pid raises
    RuntimeError."""
    try:
        p = host.subprocess.run(["ps", "-o", "pgid=", "-p", str(pid)], capture_output=True, text=True)
    except OSError as ex:
        raise RuntimeError(f"ps -o pgid= -p {pid}: {ex}") from ex
    out = p.stdout.strip()
    if p.returncode == 0 and out.isdigit():
        return int(out)
    if not host._rt().alive(pid):
        return None
    raise RuntimeError(f"ps -o pgid= -p {pid}: exit {p.returncode}, stdout {out!r}, stderr {p.stderr.strip()!r}")
