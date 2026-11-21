from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def feature_rec(team, f):
    return team.setdefault("features", {}).setdefault(f, {"state": "lanes", "lanes": [], "exchange": []})
