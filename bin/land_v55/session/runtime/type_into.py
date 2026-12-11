from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def type_into(t, team, n, line):
    """Type one line into a session's tab or Terminal window, then Enter.
    Orc and the designer are never typed into; the user types there."""
    if host.typed_off(t, n):
        return False
    tab = host.tab_of(t, team, n)
    tabs = host.live_tabs()
    if tab in tabs:
        host.tmux("send-keys", "-t", tabs[tab], "-l", line)
        host.time.sleep(0.5)
        host.tmux("send-keys", "-t", tabs[tab], "Enter")
        return True
    esc = line.replace("\\", "\\\\").replace('"', '\\"')
    return host.osa(f'''tell application "{host.TERMINAL_APP}"
        repeat with w in windows
            repeat with x in tabs of w
                if custom title of x is "{tab}" or custom title of x ends with " {tab}" then do script "{esc}" in x
            end repeat
        end repeat
    end tell''')
