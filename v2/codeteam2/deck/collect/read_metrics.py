"""read_metrics: a session's newest status-line record."""
from ._metrics_state import _metrics_state
from .cache import Cache


def read_metrics(path, sid, cache=None):
    """The last status-line record of session sid in the log, or None."""
    try:
        return _metrics_state(path, cache or Cache()).get("last", {}).get(sid)
    except OSError:
        return None
