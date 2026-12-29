"""One scan of a transcript tail: turn state and the last [codeteam] prompt."""
from dan.team.read_tail import read_tail
from dan.timefmt.epoch import epoch
from dan.transcripts.scan import scan

from .turn_source import TurnSource


def _transcript_scan(files, path, tail=400_000):
    """Scan the transcript tail for turn state and the last [codeteam] prompt's epoch and text.
    The latest relevant record determines state; missing prompt fields are None."""
    if not path:
        return "?", None, None
    if isinstance(path, TurnSource):
        turn = path.turn(files, tail)
        if turn is None:
            return "?", None, None
        state = "ended" if turn.turn_end_at is not None else "?"
        return state, turn.prompt, None if turn.prompt is None else ""
    return _scan_lines(read_tail(files, path, tail) or [])


def _scan_lines(lines):
    state, stamp, text = scan(lines)
    return state, None if text is None else (epoch(stamp) or 0.0), text
