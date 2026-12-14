"""Local wall-clock time of a timestamp."""
import datetime as dt

from dan.timefmt.display import clock_text

from ._num import _num


def _clock(ts, secs=False):
    """Local time from an epoch or ISO timestamp; `?` for a failed reading."""
    try:
        when = dt.datetime.fromtimestamp(ts) if _num(ts) is not None else dt.datetime.fromisoformat(ts)
    except (TypeError, ValueError, OverflowError, OSError):
        return "?"
    return clock_text(when.astimezone().timetuple(), secs)
