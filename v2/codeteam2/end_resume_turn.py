"""end_resume_turn: free the machine-wide agent-check resume turn (SPEC-agent-check-2026-12-02 §1.3)."""
from .resume_turn_holder import resume_turn_holder
from .update_resume_turn import update_resume_turn


def end_resume_turn(team, seat: str, starting_at: float) -> None:
    """Clear the turn when this holder (resume_turn_holder) has it; another holder's turn is left as it is."""
    holder = resume_turn_holder(team, seat, starting_at)
    update_resume_turn(lambda record: {} if all(record.get(k) == v for k, v in holder.items()) else None)
