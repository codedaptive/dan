"""ended_on_api_error: a transcript whose last answer is Claude Code's API error record (SPEC-api-retry-wait §3.1)."""

from dan.transcripts.read_tail import read_tail
from dan.transcripts.tail import decoded


def ended_on_api_error(files, path, tail=400_000) -> bool:
    """True when the transcript tail's last `assistant` record has `isApiErrorMessage: true`."""
    for r in decoded(reversed(read_tail(files, path, tail) or [])):
        if r.get("type") == "assistant":
            return r.get("isApiErrorMessage") is True
    return False
