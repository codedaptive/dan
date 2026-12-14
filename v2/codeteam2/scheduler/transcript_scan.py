"""One scan of a transcript tail: turn state and the last [codeteam] prompt."""
import codeteam_read_tail
from dan.timefmt.epoch import epoch
from dan.transcripts.scan import scan


def _transcript_scan(path, tail=400_000):
    """Scan the transcript tail for turn state and the last [codeteam] prompt's epoch and text.
    The latest relevant record determines state; missing prompt fields are None."""
    state, stamp, text = scan(codeteam_read_tail.read_tail(path, tail) or [])
    return state, None if text is None else (epoch(stamp) or 0.0), text
