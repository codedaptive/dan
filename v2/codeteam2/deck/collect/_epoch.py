"""_epoch: an ISO time's epoch seconds, or None."""
import datetime as dt


def _epoch(text):
    try:
        return dt.datetime.fromisoformat(text).timestamp()
    except (TypeError, ValueError):
        return None
