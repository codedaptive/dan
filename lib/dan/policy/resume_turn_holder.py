"""resume_turn_holder: the holder of the machine-wide agent-check resume turn (SPEC-agent-check-2026-12-02 §1.3)."""


def resume_turn_holder(team, seat: str, starting_at: float) -> dict:
    """The fields that name a holder in the turn record: the team's manifest, the seat key and the start the stop
    is for."""
    return {"team": str(getattr(team, "manifest", "")), "seat": seat, "starting_at": starting_at}
