"""The epoch of a transcript's last turn end."""
from dan.transcripts.state import turn_end

from .last_epoch import _last_epoch


def last_turn_end(files, path, tail=400_000):
    """The epoch of the transcript's last turn end (a stop_hook_summary or turn_duration record), or None."""
    return _last_epoch(files, path, turn_end, tail)
