from __future__ import annotations

import hashlib
import json
from pathlib import Path

import dan.landing.moves.records as moves_records
from dan.landing.folders.zones import widen_zone_folder
from dan.landing.land_files import (
    POSITIONS_FILE,
    PUBLISHED_MARK,
)
from dan.landing.positions.guard import recorded_positions
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def refresh_moved_zone(
    ports: LandingPorts, team: Team, notes: dict, zone: str, folder: Path, before: object, mark: str
) -> str | None:
    """Widen zone's folder to its paths at the zone's commit (widen_zone_folder, waiting out a busy ccwuji lock):
    None when the widen ran, else the record value that keeps the zone for the next pass, mark before it. A widen
    skipped because the zone's ZIT lock is held (by zit, a join, a squash or another move) keeps it as "later", and
    this function prints nothing and adds nothing to notes for it; a failed one keeps it as "failed: zone folder not
    refreshed", printed and added to notes (note_move) when `before` is not that value."""
    ran = widen_zone_folder(ports, team, zone, folder, wait=True)
    if ran:
        return None
    if ran is None:
        return f"{mark}later"
    value = f"{mark}failed: zone folder not refreshed"
    moves_records.note_move(
        ports,
        notes,
        before,
        value,
        f"zone/{zone}: failed: zone folder not refreshed",
        "failed: zone folder not refreshed",
        zone,
    )
    return value


def squash_commit(ports: LandingPorts, team: Team, change_id: str | None) -> str | None:
    """The squash's commit ID, for approved_commit to match an old-form approval and for refused_key to key on; or
    None when there is no change id or it does not resolve to one commit (no squash, or more than one, carries the
    change), and then only the zone's own unpublished approval matches."""
    if not change_id:
        return None
    try:
        return ports.history.resolve_revision(team.repo, change_id)[1]
    except JjError:
        return None


def refused_key(ports: LandingPorts, team: Team, change_id: str | None) -> str:
    """The 12-hex key a refused zone move is recorded under ("refused@<key>: <error>"): a sha256 of the recorded
    positions (POSITIONS_FILE's refs, None when missing or unreadable), the zone's squash change id (None when it has
    none) and that change's commit (None when there is no change id or it does not resolve to one commit), so a
    publish that re-records the positions, a new squash or the squash at a new commit gives a new key."""
    state = [recorded_positions(ports, team.dir / POSITIONS_FILE), change_id, squash_commit(ports, team, change_id)]
    return hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()[:12]


def backed_off(ports: LandingPorts, team: Team, before: object, change_id: str | None) -> bool:
    """Whether `before`, a zone's previous moves-record value, is a move ccwuji refused (PUBLISHED_MARK aside) recorded
    under the refused_key the zone has now, its squash out being change_id (None when it has none); the key is
    computed only for a refused value."""
    value = before.removeprefix(PUBLISHED_MARK) if isinstance(before, str) else ""
    return value.startswith("refused@") and value.startswith(f"refused@{refused_key(ports, team, change_id)}:")
