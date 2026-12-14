"""The epoch of the last transcript record a test matches."""
import codeteam_read_tail
from dan.transcripts.tail import decoded
from dan.timefmt.epoch import epoch


def _last_epoch(path, match, tail=400_000):
    """The epoch of the last record in the transcript tail for which match(record) is true, or None."""
    for r in decoded(reversed(codeteam_read_tail.read_tail(path, tail) or [])):
        if match(r):
            return epoch(r.get("timestamp"))
    return None
