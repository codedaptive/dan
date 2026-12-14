from __future__ import annotations

host: object


def ensure_zone_branch(team: Team, zone: str) -> str:
    bookmark = f"zone/{zone}"
    if not host.zone_branch_exists(team, zone):
        with host.codeteam_jj._exclusive(host.folder_lock_path(team)):
            if not host.zone_branch_exists(team, zone):
                host.git(team.repo, "branch", bookmark, team.m.get("base", "main"))
    return bookmark
