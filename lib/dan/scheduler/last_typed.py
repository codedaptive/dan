"""The epoch of a transcript's last typed prompt."""
from dan.transcripts.prompts import typed

from .last_epoch import _last_epoch


def last_typed(files, path, tail=400_000):
    """The epoch of the transcript's last typed prompt (_typed), or None. Between turns it is the only sign that
    a runtime command ran: /compact and the resume line are not [codeteam] prompts, nothing is queued when the
    session's own turn has ended, and a background lead keeps herdr's status and state_change_seq still
    (Orc-Moot #3981: Coord-CorpusKit compacted twice and its mail was held)."""
    return _last_epoch(files, path, typed, tail)
