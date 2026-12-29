"""The epoch of the last transcript record a test matches."""
from dan.timefmt.epoch import epoch
from dan.transcripts.tail import decoded

from .turn_source import TurnSource


def _last_epoch(files, path, match, tail=400_000):
    """The epoch of the last record in the transcript tail for which match(record) is true, or None."""
    for r in decoded(reversed(TurnSource.lines(files, path, tail) or [])):
        if match(r):
            return epoch(r.get("timestamp"))
    return None
