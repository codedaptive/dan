from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_jj_config(team, a):
    """`codeteam-land <manifest> jj-config`: write the team's jj config and print its path. No jj call and no repo
    setup."""
    host.require_v55("jj-config", team)
    print(host.jj_config(team))
