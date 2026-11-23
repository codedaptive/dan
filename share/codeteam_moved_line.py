"""moved_line: the line telling a queued entry to cancel and land again when its members' branches moved past their
queued tips. `land`: codeteam-land's names (entry_members, lane_entry_moved, lane_branch_head).
"""


def moved_line(team, wo: str, entry: dict, land, state: str) -> str | None:
    """The line "<wo> <state>: ..." telling wo to cancel its entry and land again when members' branches moved past
    their queued tips, or None when none moved."""
    moved = land.lane_entry_moved(team, land.entry_members(entry), land.lane_branch_head)
    if not moved:
        return None
    return (f"{wo} {state}: branches moved past their queued tips: "
            + ", ".join(f"{w} {tip[:10]} -> {head[:10]}" for w, head, tip in moved)
            + f"; land-cancel {wo}, then land {wo}")
