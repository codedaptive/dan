"""land-one: land one checked queue entry now (rule 13).

An entry that owes its integration step runs it alone, as a batch of one (queue_batch), then Stage 4 on a pass; on a
failure whose frames its diff holds it is sent back, and one whose failure matches no entry lands, the failure
becoming a fix finding (batch_verdict). Any other entry lands under the queue lock (land_entry). `land`:
codeteam-land's names (Lock, prune_queue, entry_path, die, land_entry, queue_batch, entry_members, lane_entry_moved,
lane_branch_head, REFUSED, GATE).
"""

import errno
import json
from pathlib import Path

from dan.integration.moved_line import moved_line


def _refusal(team, wo: str, entry: dict, land) -> str | None:
    """Why queue_batch would not land this owed entry (its _still_ready test), or None. A held entry whose members
    moved is told to cancel and land again; any other held entry, to release it with land-hold --release or
    wo-hold --release."""
    if entry.get("hold"):
        return (moved_line(team, wo, entry, land, "is held")
                or f"{wo} is held: release it with land-hold {wo} --release or wo-hold {wo} --release")
    if entry.get("review") != "land":
        return f"{wo}'s review is {entry.get('review')!r}, not 'land': it waits for its review"
    return None


def _outcome(team, wo: str, path: Path, entry: dict, land) -> int:
    """0 when every member landed; REFUSED while the entry is still queued, naming the moved members' branches when
    any moved; GATE when it left the queue unlanded."""
    if all(land.files.exists(team.wo_file(member).with_suffix(".landed.json")) for member, _ in land.entry_members(entry)):
        return 0
    if land.files.exists(path):
        land.error(moved_line(team, wo, entry, land, "stays queued")
              or f"{wo} stays queued: its integration step did not run to a landing")
        return land.REFUSED
    land.error(f"{wo} left the queue without every member landing: sent back")
    return land.GATE


def land_one(team, wo: str, land) -> int:
    """Land wo's queue entry; the exit code for land-one."""
    with land.Lock(team):
        land.prune_queue(team)
        path = land.entry_path(team, wo) or land.die(f"{wo} is not queued")
        entry = json.loads(land.files.read_text(path))
        if entry.get("integration") != "owed":
            return land.land_entry(team, path)
    refusal = _refusal(team, wo, entry, land)
    if refusal:
        land.error(refusal)
        return land.REFUSED
    # queue_batch takes the itest lock and then the queue lock itself, so it runs after this Lock is released.
    try:
        land.queue_batch(team, [path], land)
    except OSError as error:
        # A concurrent landing can remove the entry before the batch reads it.
        if not isinstance(error, FileNotFoundError) and error.errno != errno.ENOENT:
            raise
    return _outcome(team, wo, path, entry, land)
