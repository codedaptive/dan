from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def folder_lock_path(team: Team) -> Path:
    """The library's folder lock, in the history's state folder (.jj, or .git under ccwuji)."""
    jj = host.codeteam_jj
    return team.repo / jj.STATE_FOLDER[jj.history()] / jj.LOCK_NAME
