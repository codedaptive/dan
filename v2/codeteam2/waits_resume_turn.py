"""waits_resume_turn: whether a seat waiting for the agent-check resume turn still waits
(SPEC-agent-check-2026-12-02 §1.3)."""
from .read_resume_turn import read_resume_turn
from .resume_turn_holder import resume_turn_holder
from .resume_turn_open import resume_turn_open


def waits_resume_turn(team, seat: str, rec: dict, now: float) -> bool:
    """True when the seat is marked waiting for its current start (agents_waiting) and another holder still has the
    turn. It reads only the small turn record, with no lock: os.replace in update_resume_turn keeps the file whole."""
    starting_at = rec.get("starting_at")
    if not starting_at or rec.get("agents_waiting") != starting_at:
        return False
    return not resume_turn_open(read_resume_turn(), resume_turn_holder(team, seat, starting_at), now)
