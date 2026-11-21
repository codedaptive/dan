"""A job or agent timer: `m:ss` under an hour, else hours and minutes as `1h05`; `?` when unread."""
from ._num import _num


def _timer(s):
    if _num(s) is None:
        return "?"
    s = max(0, int(s))
    return f"{s // 60}:{s % 60:02d}" if s < 3600 else f"{s // 3600}h{s % 3600 // 60:02d}"
