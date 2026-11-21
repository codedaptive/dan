host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def type_line(target, line):
    """Retired: typed lines land in the user's own typing. Types nothing."""
    return
    kind, _, where = target.partition(":")
    if kind == "tmux":
        host.subprocess.run(["tmux", *host.tmux_server(), "send-keys", "-t", where, "-l", line], check=True)
        host.time.sleep(0.5)
        host.subprocess.run(["tmux", *host.tmux_server(), "send-keys", "-t", where, "Enter"], check=True)
    elif kind == "terminal":
        esc = line.replace("\\", "\\\\").replace('"', '\\"')
        script = f'''tell application "Terminal"
            repeat with w in windows
                repeat with x in tabs of w
                    if custom title of x is "{where}" or custom title of x ends with " {where}" then do script "{esc}" in x
                end repeat
            end repeat
        end tell'''
        host.subprocess.run(["osascript", "-e", script], check=True)
    else:
        raise ValueError(f"unknown target '{target}'")
