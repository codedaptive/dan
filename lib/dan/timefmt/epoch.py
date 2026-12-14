"""ISO timestamps in epoch seconds."""
import datetime as dt


def iso_epoch(text: str, *, expand_z: bool = False) -> float:
    """Session records historically expand Z before parsing and let the caller handle errors."""
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00") if expand_z else text).timestamp()


def epoch(text: object) -> float | None:
    """A transcript or deck timestamp, or None for missing and malformed values."""
    if not isinstance(text, str):
        return None
    try:
        return iso_epoch(text)
    except ValueError:
        return None
