from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_nudge(t: Team, args):
    """Retired: does nothing and types nothing, because a typed line lands in the user's own
    typing. Sessions read mail through their own watcher."""
    return
