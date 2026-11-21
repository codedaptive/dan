from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def window_for(t, team, name):
    """(tmux session, profile) for a session listed in windows.toml, else None."""
    if not host.WINDOWS_FILE.exists():
        return None
    keys = {f"{t.product}:{name}"}
    if name in team["lanes"]:
        keys.add(f"{t.product}:lanes")
    for w in host.tomllib.loads(host.WINDOWS_FILE.read_text()).get("window", []):
        if keys & set(w.get("members", [])):
            return w["name"], w.get("profile", "")
    return None
