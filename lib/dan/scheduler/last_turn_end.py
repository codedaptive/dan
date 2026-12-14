"""The epoch of a transcript's last turn end."""
from .last_epoch import _last_epoch


def last_turn_end(files, path, tail=400_000):
    """The epoch of the transcript's last turn end (a stop_hook_summary or turn_duration record), or None."""
    return _last_epoch(files, path, lambda r: r.get("type") == "system"
                       and r.get("subtype") in ("turn_duration", "stop_hook_summary"), tail)
