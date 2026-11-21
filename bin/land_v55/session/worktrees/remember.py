from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def remember(team, key, value):
    team.setdefault(key, [])
    if value not in team[key]:
        team[key].append(value)
