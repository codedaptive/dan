from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def open_terminal(cmd: str, profile: str, script: Path = None, title: str = ""):
    """A new Terminal window running `cmd`, in the given profile.
    Falls back to a plain window if Terminal cannot be scripted."""
    if profile:
        ok = host.osa(f'''tell application "{host.TERMINAL_APP}"
            set t to do script "{cmd}"
            set current settings of t to settings set "{profile}"
            {f'set custom title of t to "{title}"' if title else ""}
            activate
        end tell''')
        if ok:
            return
        host.warn(f"Terminal could not be scripted for profile {profile}; opening a plain window")
    if script is None:
        host.osa(f'tell application "{host.TERMINAL_APP}" to do script "{cmd}"')
        return
    host.subprocess.Popen(["open", "-a", host.TERMINAL_APP, str(script)],
                     stdout=host.subprocess.DEVNULL, stderr=host.subprocess.DEVNULL,
                     start_new_session=True)
