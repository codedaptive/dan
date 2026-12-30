from __future__ import annotations

from pathlib import Path

from dan.landing.checks.context import tool_check_base
from dan.landing.checks.record import own_diff_paths
from dan.landing.folders.affected_callers import affected_callers
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def require_own_paths_unmoved(
    ports: LandingPorts, team: Team, tree: Path, commit: str, new: str, owners: list[dict],
    *, replay_move: set[str] | None = None,
) -> list[str]:
    moved = _zone_move(ports, tree, commit, new) if replay_move is None else replay_move
    if not moved:
        return ["no zone move since the checked commit; no ccting affected call"]
    own: set[str] = set()
    for owner in owners:
        top = Path(owner["tree"])
        own.update(own_diff_paths(ports, team, top, tool_check_base(ports, team, top), owner.get("paths")))
    if touched := sorted(moved & own):
        raise RuntimeError(f"the zone move to {new[:12]} since the checked commit {commit[:12]} changed "
                           f"{', '.join(touched)} in the own diff; run tool-check again")
    return affected_callers(ports, tree, sorted(own), sorted(moved), strict=replay_move is not None)


def _zone_move(ports: LandingPorts, tree: Path, commit: str, new: str) -> set[str]:
    try:
        bases = ports.git_history.merge_bases(str(tree), commit, new)
        if not bases:
            raise RuntimeError(f"the checked commit {commit} and the new base {new} have no merge base")
        return set.intersection(*(set(ports.git_history.changed_paths(str(tree), base, new)) for base in bases))
    except GitError as error:
        raise RuntimeError(f"cannot read the zone move from {commit} to {new}: {error}") from error
