"""The epoch of a transcript's last queue enqueue."""
import datetime as dt

# _tail_lines is read on the package at call time: test_deck_cache.py's patch of
# codeteam2.scheduler._tail_lines must catch any reread.
from .. import scheduler as _pkg


def last_enqueue(path, tail=400_000):
    """The epoch of the transcript's last queue-operation enqueue record, or None. Claude Code writes one the
    moment a prompt typed during a turn joins its queue (the prompt itself is written only when it runs), so
    it shows a delivered prompt was taken in (2026-11-06: PersistenceKit's #10011 was queued behind a six-minute
    turn, then typed twice more)."""
    import json
    for line in reversed(_pkg._tail_lines(path, tail) or []):
        if '"queue-operation"' not in line or '"enqueue"' not in line:
            continue
        try:
            r = json.loads(line)
            if r.get("type") == "queue-operation" and r.get("operation") == "enqueue":
                return dt.datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).timestamp()
        except (ValueError, KeyError, AttributeError):
            continue
    return None
