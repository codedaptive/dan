"""exclude_team: mark every land tree and work tree's build output of a team, for codeteam_tm.exclude_team."""
from __future__ import annotations

host: object  # a live view of share/codeteam_tm.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_tm's behalf


def exclude_team(root: host.Path, repo: host.Path) -> int:
    """Mark every land tree and every work tree's build output of the team at root; returns how many were given."""
    return host.exclude(host.team_paths(root, repo))
