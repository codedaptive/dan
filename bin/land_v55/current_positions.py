from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def current_positions(team: Team) -> dict[str, str]:
    """Each guarded ref's full sha now; a missing ref reads as the empty string."""
    return {ref: host.git(team.repo, "rev-parse", "-q", "--verify", ref, check=False).stdout.strip()
            for ref in host.v55_refs(team)}
