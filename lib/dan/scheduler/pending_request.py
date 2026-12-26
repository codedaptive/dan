"""pending_request: a transcript ending on an unanswered API request (SPEC-api-retry-wait §1.2, §4.2)."""

from dan.timefmt.epoch import epoch
from dan.transcripts.read_tail import read_tail
from dan.transcripts.tail import decoded


def pending_request(files, path, tail=400_000):
    """(epoch, params.model) of the transcript tail's last JSON record when it is an `api-request`, else None."""
    for r in decoded(reversed(read_tail(files, path, tail) or [])):
        if r.get("type") != "api-request":
            return None
        return epoch(r.get("timestamp")), (r.get("params") or {}).get("model")
    return None
