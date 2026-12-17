from __future__ import annotations

from pathlib import Path

from dan.model.errors import JjError
from dan.model.history import ZoneMove
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def paused_replay(ports: LandingPorts, folder: Path | str | None) -> dict | None:
    """The zone folder's paused replay as `ccwuji status` answers it ({"commit", "onto", "files"}: the commit whose
    replay onto origin conflicted, the origin it was replayed onto, the files to resolve), or None when the folder is
    not paused, folder is None, or ccwuji refuses (codeteam_ccwuji raises JjError for a missing folder too). wait False:
    a held folders lock is a refusal, not a wait, whether or not the caller holds a ZIT lock."""
    if folder is None:
        return None
    try:
        answer = ports.history.codeteam_ccwuji(["status"], folder, actor=None, wait=False)
    except JjError:
        return None
    return answer.get("paused") if answer.get("outcome") == "paused" else None


def paused_move(ports: LandingPorts, team: Team, key: str, move: ZoneMove, folder: Path | None) -> ZoneMove:
    """Read the paused commit and its conflicts, even on a later move attempt."""
    if move.status != "conflicted" or not (paused := paused_replay(ports, folder)):
        return move
    return ZoneMove("conflicted", {paused["commit"]: tuple(paused["files"])}, None, None, None)
