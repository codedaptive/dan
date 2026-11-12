from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def v55_refs(team: Team) -> list[str]:
    """The refs the v5.5 guard checks: integration and base (one ref when they name the same branch, as on a lab team
    by default; a lab's [land] integration can name another branch)."""
    return list(dict.fromkeys([f"refs/heads/{team.integration}", f"refs/heads/{team.m.get('base', 'main')}"]))
