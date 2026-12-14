from dan.model.errors import ClockError


def duration(seconds: float) -> float:
    """Dan's sleep and finite wait bounds must fit a signed nanosecond interval."""
    if not 0 <= seconds < (2**63 - 1) / 1e9:
        raise ClockError(f"invalid duration: {seconds}")
    return seconds
