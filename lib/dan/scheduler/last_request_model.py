"""last_request_model: the model of a transcript's last API request (SPEC-api-retry-wait §3.5)."""

from dan.transcripts.read_tail import read_tail
from dan.transcripts.tail import decoded


def last_request_model(files, path, tail=400_000):
    """`params.model` of the last `api-request` record in the transcript tail, whatever follows it, or None."""
    for r in decoded(reversed(read_tail(files, path, tail) or [])):
        if r.get("type") == "api-request":
            return (r.get("params") or {}).get("model")
    return None
