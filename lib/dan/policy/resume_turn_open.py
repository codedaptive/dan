"""resume_turn_open: whether the machine-wide agent-check resume turn is open to a holder
(SPEC-agent-check-2026-12-02 §1.3)."""

# §1.3: the next seat is stopped once the last one has had its check after the resume, "or 60 seconds after that
# stop, whichever comes first"; a holder that never releases (a crash, a cancelled resume) frees the turn here.
RESUME_TURN_S = 60


def resume_turn_open(record: dict, holder: dict, now: float) -> bool:
    """True when `record` has no numeric `at`, its `at` is RESUME_TURN_S or more before `now`, or every field of
    `holder` (resume_turn_holder) matches it; False while another holder has the turn."""
    at = record.get("at")
    return (not isinstance(at, (int, float)) or now - at >= RESUME_TURN_S
            or all(record.get(k) == v for k, v in holder.items()))
