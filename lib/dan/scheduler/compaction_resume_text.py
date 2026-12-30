"""The prompt a seat gets for a queued resume command, rendered when it is delivered."""
from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.team import Session
from dan.team.team_seat_recovery import seat_recovery

if TYPE_CHECKING:
    from .runtime import Runtime


def compaction_resume_text(rt: Runtime, s: Session, command: str) -> str:
    """The seat's recovery order with the handoff its ledger holds now; `command` is named for reference only."""
    target = rt.team.ports.seats.launch_target(rt.team.team_json(), s.key)
    recovery = seat_recovery(rt.files, rt.team.product, rt.team.manifest, s.display, target.session_dir)
    return ("Compaction done. Follow the recovery order in this message before you run any command file or act on "
            f"mail. {recovery} Then carry on with the work in progress. For reference only: {command}. Do not run or "
            "repeat its steps; where it differs, this message holds.")
