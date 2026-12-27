from collections.abc import Callable
from functools import wraps

from .lead_state import ROUND_LEADS


def patrol_round(collect: Callable) -> Callable:
    """Keep lane charges and completed lane and lead judgments only across deferred calls."""
    @wraps(collect)
    def run(ports, team, status, st, store, now=None, log=None, reads=None):
        if reads is None:
            return collect(ports, team, status, st, store, now, log, reads, judged={}, charged=set())
        key = ("patrol_lanes", str(team.dir))
        judged, charged = reads.setdefault(key, ({}, set()))
        reads.setdefault(ROUND_LEADS, {})
        retry = False
        try:
            lines = collect(ports, team, status, st, store, now, log, reads, judged=judged, charged=charged)
            retry = lines is None
            return lines
        finally:
            if not retry:
                reads.pop(key, None)
                reads.pop(ROUND_LEADS, None)

    return run
