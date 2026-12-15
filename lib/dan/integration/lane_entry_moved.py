"""lane_entry_moved: the members of a v5.4 queue entry whose work-order branch moved past its queued tip."""
from collections.abc import Callable
from pathlib import Path

from dan.review.changes import lane_moved_tips


def lane_entry_moved(team, members: list[tuple[str, str]],
                     branch_head: Callable[[Path, str | None], str | None]) -> list[tuple[str, str, str]]:
    """(wo, head, queued tip) for each moved member, in order; each member's head is branch_head(team.repo, its
    record's branch). The caller passes branch_head (lane_branch_head) so the git read can be replaced."""
    return lane_moved_tips(members, lambda wo: branch_head(team.repo, team.wo(wo).get("branch")))
