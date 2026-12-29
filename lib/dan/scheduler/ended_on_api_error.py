"""ended_on_api_error: a transcript whose last answer is Claude Code's API error record (SPEC-api-retry-wait §3.1)."""

from dan.transcripts.tail import decoded

from .turn_source import TurnSource


def ended_on_api_error(files, path, tail=400_000) -> bool:
    """True when the transcript tail's last `assistant` record has `isApiErrorMessage: true`."""
    if isinstance(path, TurnSource):
        turn = path.turn(files, tail)
        return turn is not None and turn.error is not None
    for r in decoded(reversed(TurnSource.lines(files, path, tail) or [])):
        if r.get("type") == "assistant":
            return r.get("isApiErrorMessage") is True
    return False
