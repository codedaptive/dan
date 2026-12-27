from dan.model.errors import ClockError

DURATION_BOUND = (2**63 - 1) / 1e9


def duration(seconds: float) -> float:
    if not 0 <= seconds < DURATION_BOUND:
        raise ClockError(f"invalid duration: {seconds}")
    return seconds
