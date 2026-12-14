"""The epoch of a transcript's last prompt typed by a person, not by codeteam."""
from dan.transcripts.prompts import record_prompt, typed

from .last_epoch import _last_epoch


def last_own_line(files, path, tail=400_000):
    """The epoch of the transcript's last typed prompt (_typed) that is not a [codeteam] prompt, or None: for a
    session Bob types in, his last line, which is what its idle clock counts from in clear mode."""
    return _last_epoch(files, path, lambda r: typed(r) and record_prompt(r) is None, tail)
