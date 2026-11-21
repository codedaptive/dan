"""One collect pass for the live deck (terminal or --web), keeping the last good snapshot on a failure."""
import time
import traceback

from ._log import _log


def _refresh(collect, names, cache, thresholds, alert_log, last, disk=None):
    """One collect() pass, as (snapshot, alerts kept for the session). A failure is logged and `last` (the
    previous pair) stays on screen."""
    try:
        snap = collect.collect(names, cache=cache, thresholds=thresholds, disk=disk)
        return snap, alert_log.update(snap.get("alerts") or [], snap.get("at") or time.time())
    except Exception:  # the screen outlives any one bad refresh
        _log(traceback.format_exc())
        return last
