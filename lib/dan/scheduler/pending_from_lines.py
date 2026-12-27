from dan.timefmt.epoch import epoch
from dan.transcripts.tail import decoded


def pending_from_lines(lines: list[str]) -> tuple[float | None, str | None] | None:
    """Return the time and model if the last decoded record is an API request."""
    for r in decoded(reversed(lines)):
        if r.get("type") != "api-request":
            return None
        return epoch(r.get("timestamp")), (r.get("params") or {}).get("model")
    return None
