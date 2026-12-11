from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def load_team(t, write=False):
    """Read team.json. With write=True, first take the team lock and hold it until
    this command exits, so two commands never overwrite each other's changes."""
    if write and host._TEAM_LOCK is None and t.team_file.parent.exists():
        import fcntl
        host._TEAM_LOCK = open(t.team_file.with_suffix(".lock"), "a")
        fcntl.flock(host._TEAM_LOCK, fcntl.LOCK_EX)
    team = host.load_json(t.team_file, None)
    if not team:
        host.sys.exit(f"no team at {t.home}; run codeteam init first")
    return team
