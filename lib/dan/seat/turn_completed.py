from datetime import datetime
from typing import Literal

from dan.transcripts.turn_evidence import turn_evidence


def turn_completed(transcript: bytes, *, since: datetime) -> Literal["completed", "aborted", "none"]:
    return turn_evidence(transcript, since=since).status
