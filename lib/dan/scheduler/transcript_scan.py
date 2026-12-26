"""One scan of a transcript tail: turn state and the last [codeteam] prompt."""
from dan.timefmt.epoch import epoch
from dan.transcripts.read_tail import read_tail
from dan.transcripts.scan import scan


def _transcript_scan(files, path, tail=400_000):
    """Scan the transcript tail for turn state and the last [codeteam] prompt's epoch and text.
    The latest relevant record determines state; missing prompt fields are None."""
    state, stamp, text = scan(read_tail(files, path, tail) or [])
    return state, None if text is None else (epoch(stamp) or 0.0), text
