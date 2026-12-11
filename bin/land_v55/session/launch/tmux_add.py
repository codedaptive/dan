from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def tmux_add(session, tab, script):
    """Run the launch script as a tab named `tab` in tmux session `session`. With no tmux server, Terminal starts it
    when it can (share/codeteam_tmux_terminal_start.py says why); otherwise the server starts detached."""
    cmd = f"/bin/bash -l '{script}'"
    if str(host.TOOL_DIR / "share") not in host.sys.path:
        host.sys.path.insert(0, str(host.TOOL_DIR / "share"))
    from codeteam_tmux_terminal_start import tmux_terminal_start
    if host.tmux("has-session", "-t", f"={session}").returncode == 0:
        r = host.tmux("new-window", "-d", "-t", f"={session}:", "-n", tab, cmd)
    else:
        r = tmux_terminal_start(session, tab, cmd, tmux=host.tmux, osa=host.osa, warn=host.warn, tmux_bin=host.TMUX, socket=host.TMUX_SOCKET,
                                terminal_app=host.TERMINAL_APP, wait_s=host.TMUX_START_WAIT_S)
        if r is not None:
            host.tmux_setup()
    if r is None:
        r = host.tmux("new-session", "-d", "-s", session, "-n", tab, "-x", "220", "-y", "60", cmd)
        if r.returncode == 0:
            host.tmux_setup()
    if r.returncode:
        host.sys.exit(f"tmux could not start {tab} in {session}: {r.stderr.strip()}")
    # Keep the tab named after the session, whatever title the program sets.
    host.tmux("set-option", "-w", "-t", f"={session}:{tab}", "automatic-rename", "off")
    host.tmux("set-option", "-w", "-t", f"={session}:{tab}", "allow-rename", "off")
