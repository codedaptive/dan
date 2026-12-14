"""One collect pass for the live deck (terminal or --web), keeping the last good snapshot on a failure."""
import traceback

from .log_error import log_error


def _refresh(ports, collect, names, cache, thresholds, alert_log, last):
    """One collect() pass, as (snapshot, alerts kept for the session). A failure is logged and `last` (the
    previous pair) stays on screen."""
    try:
        snap = collect.collect(ports, names, cache=cache, thresholds=thresholds)
        return snap, alert_log.update(snap.get("alerts") or [], snap.get("at") or ports.clock.now())
    except Exception:  # the screen outlives any one bad refresh
        log_error(ports, traceback.format_exc())
        return last
