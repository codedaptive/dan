from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def release_team_lock():
    """Release the team lock load_team(write=True) took, after the caller has saved."""
    if host._TEAM_LOCK is not None:
        host._TEAM_LOCK.close()
        host._TEAM_LOCK = None
