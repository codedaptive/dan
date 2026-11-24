from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def changed_since(team: Team, P: str, C: str) -> list[str] | None:
    """The files changed from P to C in the team's repository, or None when git cannot say (SPEC v5.5 Stage 7 steps 1
    and 5, creator #7311): an unknown change is never read as no change."""
    diff = host.git(team.repo, "diff", "--name-only", P, C, check=False)
    return diff.stdout.splitlines() if diff.returncode == 0 and isinstance(diff.stdout, str) else None
