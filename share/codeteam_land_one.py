"""land-one: land one checked queue entry now (rule 13).

An entry that owes its integration step runs it alone, as a batch of one (queue_batch), then Stage 4 on a pass; on a
failure whose frames its diff holds it is sent back, and one whose failure matches no entry lands, the failure
becoming a fix finding (batch_verdict). Any other entry lands under the queue lock (land_entry). `land`:
codeteam-land's names (Lock, prune_queue, entry_path, die, land_entry, queue_batch, entry_members, lane_entry_moved,
lane_branch_head, REFUSED, GATE).
"""

import json
import sys
from pathlib import Path


def _moved_line(team, wo: str, entry: dict, land, state: str) -> str | None:
    """The line "<wo> <state>: ..." telling wo to cancel its entry and land again when members' branches moved past
    their queued tips, or None when none moved."""
    moved = land.lane_entry_moved(team, land.entry_members(entry), land.lane_branch_head)
    if not moved:
        return None
    return (f"{wo} {state}: branches moved past their queued tips: "
            + ", ".join(f"{w} {tip[:10]} -> {head[:10]}" for w, head, tip in moved)
            + f"; land-cancel {wo}, then land {wo}")


def _refusal(team, wo: str, entry: dict, land) -> str | None:
    """Why queue_batch would not land this owed entry (its _still_ready test), or None. A held entry whose members
    moved is told to cancel and land again; any other held entry, to release it with land-hold."""
    if entry.get("hold"):
        return _moved_line(team, wo, entry, land, "is held") or f"{wo} is held: release it with land-hold {wo} first"
    if entry.get("review") != "land":
        return f"{wo}'s review is {entry.get('review')!r}, not 'land': it waits for its review"
    return None


def _outcome(team, wo: str, path: Path, entry: dict, land) -> int:
    """0 when every member landed; REFUSED while the entry is still queued, naming the moved members' branches when
    any moved; GATE when it left the queue unlanded."""
    if all(team.wo_file(member).with_suffix(".landed.json").exists() for member, _ in land.entry_members(entry)):
        return 0
    if path.exists():
        print(_moved_line(team, wo, entry, land, "stays queued")
              or f"{wo} stays queued: its integration step did not run to a landing", file=sys.stderr)
        return land.REFUSED
    print(f"{wo} left the queue without every member landing: sent back", file=sys.stderr)
    return land.GATE


def land_one(team, wo: str, land) -> int:
    """Land wo's queue entry; the exit code for land-one."""
    with land.Lock(team):
        land.prune_queue(team)
        path = land.entry_path(team, wo) or land.die(f"{wo} is not queued")
        entry = json.loads(path.read_text())
        if entry.get("integration") != "owed":
            return land.land_entry(team, path)
    refusal = _refusal(team, wo, entry, land)
    if refusal:
        print(refusal, file=sys.stderr)
        return land.REFUSED
    # queue_batch takes the itest lock and then the queue lock itself, so it runs after this Lock is released.
    try:
        land.queue_batch(team, [path], land)
    except FileNotFoundError:
        pass                            # the entry left the queue meanwhile; _outcome reads where it went
    return _outcome(team, wo, path, entry, land)
