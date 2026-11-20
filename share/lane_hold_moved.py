"""lane_hold_moved: hold a v5.4 queue entry whose members' branches moved past their queued tips.

Stage 4 merges the queued tips and then deletes each branch, so a commit made after `land` queued the entry would be
dropped from the branch. The entry is held instead (ready_batch skips a held entry, so the NOTE goes once) and each
moved member's zone is told to cancel the entry and land again.
"""
import json
import sys
from collections.abc import Callable
from pathlib import Path

from lane_entry_moved import lane_entry_moved


def lane_hold_moved(team, p: Path, entry: dict, members: list[tuple[str, str]],
                    session_of: Callable[[object, str], str],
                    branch_head: Callable[[Path, str | None], str | None]) -> bool:
    """Whether a member moved. If one did: entry["hold"] is set on the dict passed in and written to p, each moved
    member's zone (session_of(team, zone)) gets one NOTE, and one line goes to stderr. Else nothing is written."""
    moved = lane_entry_moved(team, members, branch_head)
    if not moved:
        return False
    entry["hold"] = True
    p.write_text(json.dumps(entry, indent=1) + "\n")
    for wo, head, tip in moved:
        team.notify(session_of(team, team.wo(wo)["zone"]), "NOTE",
                    f"{wo}: its branch moved past the tip queued for landing ({tip[:10]} -> {head[:10]}), so its "
                    f"queue entry is held. To land the new commits: land-cancel {wo}, then land {wo}.")
    print(f"{entry['wo']}: held; branches moved past their queued tips: "
          + ", ".join(f"{wo} {tip[:10]} -> {head[:10]}" for wo, head, tip in moved)
          + f"; land-cancel {entry['wo']}, then land {entry['wo']}", file=sys.stderr)
    return True
