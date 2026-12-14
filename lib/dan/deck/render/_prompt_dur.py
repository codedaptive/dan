"""How long a session's permission question has waited, as a duration: the flag's permission_prompt_for_s when it
is a number, else now less the record's prompt_first_seen, else now less its prompt_since, else `?`."""
from dan.timefmt.duration import duration

from ._num import _num


def _prompt_dur(s, f, now):
    shown = _num(f.get("permission_prompt_for_s"))
    if shown is not None:
        return duration(shown)
    start = _num(s.get("prompt_first_seen"))
    if start is None:
        start = _num(s.get("prompt_since"))
    return duration(None if start is None else now - start)
