"""The epoch of a transcript's last prompt typed by a person, not by codeteam."""
from .last_epoch import _last_epoch
from .last_typed import _typed
from .record_prompt import _record_prompt


def last_own_line(path, tail=400_000):
    """The epoch of the transcript's last typed prompt (_typed) that is not a [codeteam] prompt, or None: for a
    session Bob types in, his last line, which is what its idle clock counts from in clear mode."""
    return _last_epoch(path, lambda r: _typed(r) and _record_prompt(r) is None, tail)
