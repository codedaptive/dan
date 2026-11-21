from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def session_channel(t, team, n):
    if n in team["lanes"]:
        return t.lane_channel(n)
    if n in t.assistants:
        return t.assistant_channel(n)
    return t.general
