"""The epoch of a transcript's last queue enqueue."""
from dan.timefmt.epoch import epoch
from dan.transcripts.read_tail import read_tail


def last_enqueue(files, path, tail=400_000):
    """The epoch of the transcript's last queue-operation enqueue record, or None. Claude Code writes one the
    moment a prompt typed during a turn joins its queue (the prompt itself is written only when it runs), so
    it shows a delivered prompt was taken in (2026-11-06: PersistenceKit's #10011 was queued behind a six-minute
    turn, then typed twice more)."""
    import json
    for line in reversed(read_tail(files, path, tail) or []):
        if '"queue-operation"' not in line or '"enqueue"' not in line:
            continue
        try:
            r = json.loads(line)
            if r.get("type") == "queue-operation" and r.get("operation") == "enqueue":
                stamp = epoch(r.get("timestamp"))
                if stamp is not None:
                    return stamp
        except (ValueError, KeyError, AttributeError):
            continue
    return None
