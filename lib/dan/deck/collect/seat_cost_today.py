"""seat_cost_today: what the sessions under one folder cost today."""
from ._local_midnight import _local_midnight
from ._metrics_state import _metrics_state
from .cache import Cache


def _under(path, root):
    return path is not None and (path == root or str(path).startswith(f"{root}/"))


def seat_cost_today(ports, path, now, cache=None, root=None):
    """Today's spend across the sessions in the log whose last record is today (and whose folder is under root),
    each counted at its last total_cost_usd. A lower bound when the log was first read from mid-file
    (cache.follow[("metrics", path)]["partial"]); a session's total includes any spend before midnight."""
    try:
        last = _metrics_state(ports, path, cache or Cache()).get("last", {})
    except OSError:
        return None
    midnight = _local_midnight(now)
    return float(sum(m["cost_usd"] or 0 for m in last.values()
                     if m["ts"] is not None and m["ts"] >= midnight and (root is None or _under(m["cwd"], root))))
