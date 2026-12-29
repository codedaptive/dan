"""last_request_model: the model of a transcript's last API request (SPEC-api-retry-wait §3.5)."""

from dan.transcripts.tail import decoded

from .turn_source import TurnSource


def last_request_model(files, path, tail=400_000):
    """`params.model` of the last `api-request` record in the transcript tail, whatever follows it, or None."""
    if isinstance(path, TurnSource):
        turn = path.turn(files, tail)
        return turn.model if turn else None
    for r in decoded(reversed(TurnSource.lines(files, path, tail) or [])):
        if r.get("type") == "api-request":
            return (r.get("params") or {}).get("model")
    return None
