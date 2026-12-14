"""The epoch of a transcript's last prompt typed by a person, not by codeteam."""
from .last_epoch import _last_epoch
from dan.transcripts.prompts import record_prompt, typed


def last_own_line(path, tail=400_000):
    """The epoch of the transcript's last typed prompt (_typed) that is not a [codeteam] prompt, or None: for a
    session Bob types in, his last line, which is what its idle clock counts from in clear mode."""
    return _last_epoch(path, lambda r: typed(r) and record_prompt(r) is None, tail)
