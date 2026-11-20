"""lane_moved_tips: the members of a v5.4 queue entry whose branch moved after `land` queued it.

A queue entry records each member's tip when `land` queued it, and Stage 4 merges those tips and then deletes the
branch while it still points at its tip. A commit made on the branch after queueing is not in the merge, so the
landing compares each queued tip with the branch's head first and refuses an entry whose branch moved (a commit
made after that check keeps its branch: lane_cleanup_landing).
"""
from collections.abc import Callable


def lane_moved_tips(members: list[tuple[str, str]],
                    head_of: Callable[[str], str | None]) -> list[tuple[str, str, str]]:
    """(wo, head, queued tip) for each member, in order, whose branch has a head that is not its queued tip; a member
    with no branch head (None or empty) is not counted as moved."""
    return [(wo, head, tip) for wo, tip in members if (head := head_of(wo)) and head != tip]
