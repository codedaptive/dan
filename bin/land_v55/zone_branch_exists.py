from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_branch_exists(team: Team, zone: str) -> bool:
    """Whether team.repo has the git branch zone/<zone>. git runs in team.repo, so a team.repo that is missing (git
    cannot start there) or has no git repo at or above it answers no branch; one inside another git repo is asked in
    that repo."""
    try:
        return not host.git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/zone/{zone}", check=False).returncode
    except OSError:
        return False
