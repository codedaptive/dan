"""lane_hold_moved: hold a v5.4 queue entry whose members' branches moved past their queued tips.

Stage 4 merges the queued tips, so a commit made after `land` queued the entry would not land and its branch would
no longer match the entry. The entry is held instead (ready_batch skips a held entry, so the NOTE goes once) and each
moved member's zone is told to cancel the entry and land again. The hold says who set it, when and why:
{"by": "codeteam-land", "at": <local ISO time to the second, as land's now() writes it>, "because": <the moved
members' queued tips and heads>}.
"""
import datetime as dt
import json
import sys
from collections.abc import Callable
from pathlib import Path

from lane_entry_moved import lane_entry_moved


def lane_hold_moved(team, p: Path, entry: dict, members: list[tuple[str, str]],
                    session_of: Callable[[object, str], str],
                    branch_head: Callable[[Path, str | None], str | None]) -> bool:
    """Whether a member moved. If one did: entry["hold"] is set to {"by", "at", "because"} on the dict passed in and
    written to p, each moved member's zone (session_of(team, zone)) gets one NOTE, and one line goes to stderr. Else
    nothing is written."""
    moved = lane_entry_moved(team, members, branch_head)
    if not moved:
        return False
    because = "branches moved past their queued tips: " + ", ".join(
        f"{wo} {tip[:10]} -> {head[:10]}" for wo, head, tip in moved)
    entry["hold"] = {"by": "codeteam-land", "at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                     "because": because}
    p.write_text(json.dumps(entry, indent=1) + "\n")
    for wo, head, tip in moved:
        team.notify(session_of(team, team.wo(wo)["zone"]), "NOTE",
                    f"{wo}: its branch moved past the tip queued for landing ({tip[:10]} -> {head[:10]}), so its "
                    f"queue entry is held. To land the new commits: land-cancel {wo}, then land {wo}.")
    print(f"{entry['wo']}: held; {because}; land-cancel {entry['wo']}, then land {entry['wo']}", file=sys.stderr)
    return True
