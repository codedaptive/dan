from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def press_enter(t, team, n):
    """Enter in a session's tmux tab; never in Orc or the designer."""
    if host.typed_off(t, n):
        return False
    tabs = host.live_tabs()
    tab = host.tab_of(t, team, n)
    if tab in tabs:
        host.tmux("send-keys", "-t", tabs[tab], "Enter")
        return True
    return False
