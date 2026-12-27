"""pending_request: a transcript ending on an unanswered API request (SPEC-api-retry-wait §1.2, §4.2)."""

from dan.transcripts.read_tail import read_tail

from .pending_from_lines import pending_from_lines

PENDING_TAIL = 400_000


def pending_request(files, path, tail=PENDING_TAIL) -> tuple[float | None, str | None] | None:
    """(epoch, params.model) of the transcript tail's last JSON record when it is an `api-request`, else None."""
    return pending_from_lines(read_tail(files, path, tail) or [])
