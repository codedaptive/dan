from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def folder_lock_path(team: Team) -> Path:
    """The library's folder lock, in the repository's .git."""
    return team.repo / host.codeteam_jj.STATE_FOLDER["ccwuji"] / host.codeteam_jj.LOCK_NAME
