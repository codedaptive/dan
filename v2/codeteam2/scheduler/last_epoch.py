"""The epoch of the last transcript record a test matches."""
# _tail_lines is read on the package at call time: test_deck_cache.py's patch of
# codeteam2.scheduler._tail_lines must catch any reread.
from .. import scheduler as _pkg
from ..helpers.record_epoch import _epoch


def _last_epoch(path, match, tail=400_000):
    """The epoch of the last record in the transcript tail for which match(record) is true, or None."""
    import json
    for line in reversed(_pkg._tail_lines(path, tail) or []):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if match(r):
            return _epoch(r)
    return None
