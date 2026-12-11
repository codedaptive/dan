from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def tab_of(t, team, n):
    return host.coord_name(n) if n in team["lanes"] else t.display(n)
