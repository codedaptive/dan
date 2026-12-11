from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def launch_dirs(t, team):
    dirs = [t.repo if n == "orc" else t.assistant_cwd(n) for n in t.staff()]
    dirs += [host.lane_cwd(t, n, r) for n, r in team["lanes"].items()]
    return sorted({str(d) for d in dirs})
