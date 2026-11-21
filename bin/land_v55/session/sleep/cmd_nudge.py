from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_nudge(t: Team, args):
    """Run by cron each minute; spends no tokens. For each session with a tab,
    when a message addressed to it has landed since its last nudge, type one
    line into its tab telling it to read its inbox.
    Retired: typed lines land in the user's own typing. Sessions read mail
    through their own watcher."""
    return
    team = host.load_team(t)
    tabs = host.live_tabs()
    for n in [*t.staff(), *team["lanes"]]:
        tab = host.tab_of(t, team, n)
        if tab not in tabs and host.windows_mode() == "terminal":
            sid = host.load_json(t.sessions_file, {}).get(n, {}).get("id", "")
            if sid and host.session_live(sid):
                tabs[tab] = "terminal"
        if tab not in tabs:
            continue
        if host.watcher_running(t, n):
            continue  # its own watcher wakes it; the nudge is the fallback
        files = host.waiting_files(t, n)
        mark = t.inbox(n) / "nudged.txt"
        done = set(mark.read_text().split()) if mark.exists() else set()
        new = [f.name for f in files if f.name not in done]
        if not new:
            continue
        line = f"Messages waiting: run `{t.cmd('watch')} {n} --now` and carry out the requests it prints, as your role file directs."
        if tabs[tab] == "terminal":
            esc = line.replace("\\", "\\\\").replace('"', '\\"')
            host.osa(f'''tell application "{host.TERMINAL_APP}"
                repeat with w in windows
                    repeat with x in tabs of w
                        if custom title of x is "{tab}" or custom title of x ends with " {tab}" then do script "{esc}" in x
                    end repeat
                end repeat
            end tell''')
        else:
            # Claude Code reads keys that arrive in one burst as a paste, where
            # Enter is a newline. Type the line, pause, then send Enter alone.
            # A nudge line already near the bottom of the pane is one that
            # did not submit: send Enter for it instead of typing another.
            pane = host.tmux("capture-pane", "-p", "-t", tabs[tab]).stdout
            bottom = "\n".join(pane.rstrip().splitlines()[-8:])
            if "Messages waiting: run" not in bottom:
                host.tmux("send-keys", "-t", tabs[tab], "-l", line)
                host.time.sleep(0.5)
            host.tmux("send-keys", "-t", tabs[tab], "Enter")
        mark.write_text("\n".join(sorted({f.name for f in files})) + "\n")
        host.say_line(f"{tab}: nudged ({len(new)} new)")
