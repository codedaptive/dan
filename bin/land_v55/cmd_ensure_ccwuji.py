"""ensure-ccwuji: set the repository up for ccwuji once (ensure_ccwuji_repo), an entry for runtime's init.

A second run finds the marker and answers "ensure-ccwuji: already done", changing nothing.
"""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_ensure_ccwuji(team, a):
    host.require_v55("ensure-ccwuji", team)
    if host.ensure_ccwuji_repo(team):
        print(f"ensure-ccwuji: set up {team.repo}")
    else:
        print("ensure-ccwuji: already done")
