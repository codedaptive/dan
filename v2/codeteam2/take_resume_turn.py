"""take_resume_turn: claim the machine-wide turn to stop a seat for its agent-check resume
(SPEC-agent-check-2026-12-02 §1.3)."""
from .resume_turn_holder import resume_turn_holder
from .resume_turn_open import resume_turn_open
from .update_resume_turn import update_resume_turn


def take_resume_turn(team, seat: str, starting_at: float, now: float) -> bool:
    """True, with the turn recorded for this holder at `now`, when resume_turn_open says the turn is open to it.
    False, writing nothing, while another holder has it."""
    holder = resume_turn_holder(team, seat, starting_at)
    return update_resume_turn(lambda record: {**holder, "at": now} if resume_turn_open(record, holder, now)
                              else None) is not None
