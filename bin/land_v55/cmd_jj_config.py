from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_jj_config(team, a):
    """Write the team's jj config and print its path. No jj call and no repo setup: a session start runs it (S-4)."""
    host.require_v55("jj-config", team)
    print(host.jj_config(team))
