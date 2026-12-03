"""_epoch: a transcript record's timestamp as an epoch."""
import datetime as dt


def _epoch(r):
    """A transcript record's timestamp as an epoch, or None when it has none or it does not parse."""
    try:
        return dt.datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).timestamp()
    except (KeyError, ValueError, AttributeError):
        return None
