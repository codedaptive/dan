"""The epoch of a transcript's last turn end."""
from dan.transcripts.state import turn_end

from .last_epoch import _last_epoch
from .turn_source import TurnSource


def last_turn_end(files, path, tail=400_000):
    """The epoch of the transcript's last turn end, or None."""
    if isinstance(path, TurnSource):
        turn = path.turn(files, tail)
        return turn.turn_end_at if turn else None
    return _last_epoch(files, path, turn_end, tail)
